"""Unit tests for src/ai/generator.py (generate_social_post, refine_post, parser)."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.ai import generator
from src.ai.generator import (
    generate_social_post,
    refine_post,
    resolve_model_candidates,
    self_healing_json_parser,
)

REQUIRED_KEYS = {"hook", "body", "cta", "hashtags", "full_post", "platform", "style", "model_name", "engine_used"}

FB_JSON = {
    "hook": "Điều bất ngờ về AI",
    "body": "Đoạn 1.\n\nĐoạn 2.\n\nĐoạn 3.",
    "cta": "Bạn nghĩ sao về chuyện này?",
    "hashtags": ["#AI", "#CongNghe", "#Tin"],
    "full_post": "Điều bất ngờ về AI\n\nĐoạn 1.\n\nBạn nghĩ sao về chuyện này?\n\n#AI #CongNghe #Tin",
}


def _patched(raw: str):
    return patch.multiple(
        generator,
        detect_router_base_url=lambda: "http://127.0.0.1:20128/v1",
        execute_chat_completion=lambda *a, **k: (raw, "ag/gemini-4-hydrogen-medium"),
    )


class TestModelCandidates:
    def test_prioritizes_gemini_4_hydrogen_with_ag_prefix(self):
        models = resolve_model_candidates()
        assert models
        assert "gemini-4-hydrogen" in models[0]
        assert all(m.startswith("ag/") for m in models)
        assert not any("argon" in m or m == "agy" for m in models)


class TestGenerateSocialPost:
    @pytest.mark.parametrize("platform", ["facebook", "threads"])
    def test_contract(self, platform):
        with _patched(json.dumps(FB_JSON)):
            res = generate_social_post("Tiêu đề", "Tóm tắt", platform=platform, style="trend")
        assert REQUIRED_KEYS <= set(res)
        assert res["platform"] == platform
        assert res["engine_used"] == "gemini"
        assert isinstance(res["hashtags"], list)

    def test_markdown_fenced_json(self):
        with _patched("```json\n" + json.dumps(FB_JSON) + "\n```"):
            res = generate_social_post("T", "S")
        assert res["hook"] == FB_JSON["hook"]

    def test_gateway_failure_raises_error(self):
        def boom(*a, **k):
            raise RuntimeError("down")

        with patch.multiple(generator, detect_router_base_url=lambda: "http://x/v1", execute_chat_completion=boom):
            with pytest.raises(RuntimeError):
                generate_social_post("T", "S")

    def test_empty_response_raises_error(self):
        with _patched("   "):
            with pytest.raises(RuntimeError):
                generate_social_post("T", "S")


class TestRefinePost:
    def test_refine_returns_contract(self):
        with _patched(json.dumps(FB_JSON)):
            res = refine_post("bài cũ", ["Thiếu CTA"], platform="facebook", title="T", summary="S")
        assert REQUIRED_KEYS <= set(res)
        assert res["style"] == "optimized"
        assert res["platform"] == "facebook"

    def test_refine_threads(self):
        with _patched(json.dumps(FB_JSON)):
            res = refine_post("bài cũ", [], platform="threads")
        assert res["platform"] == "threads"

    @pytest.mark.parametrize("style,expected_hint", [("deep", "DEEP"), ("brief", "BRIEF")])
    def test_refine_preserves_selected_style_prompt(self, style, expected_hint):
        captured = {}

        def fake_exec(base_url, api_key, models, messages):
            captured["system"] = messages[0]["content"]
            return json.dumps(FB_JSON), "ag/gemini-4-hydrogen-medium"

        with patch.multiple(generator, detect_router_base_url=lambda: "http://x/v1", execute_chat_completion=fake_exec):
            refine_post("bài cũ", ["Thiếu CTA"], platform="facebook", title="T", summary="S", style=style)
        assert expected_hint in captured["system"]

    def test_refine_gateway_failure_raises_error(self):
        def boom(*a, **k):
            raise RuntimeError("down")

        with patch.multiple(generator, detect_router_base_url=lambda: "http://x/v1", execute_chat_completion=boom):
            with pytest.raises(RuntimeError):
                refine_post("bài cũ", ["Thiếu CTA"], platform="facebook")

    def test_extract_missing_source_terms_finds_unmatched_bigrams_and_unigrams(self):
        src = "NVIDIA ra mắt chip Blackwell B200 đạt hiệu năng 20 PFLOPS tại Việt Nam"
        post = "Bài viết nói về phần cứng mới rất mạnh tại Việt Nam."
        missing = generator.extract_missing_source_terms(src, post, max_terms=6)
        joined = " ".join(missing).lower()
        assert "blackwell" in joined
        assert "nvidia" in joined or "b200" in joined
        assert "việt nam" not in joined

    def test_refine_low_cosine_injects_missing_keywords_and_tightens_fb_length(self):
        captured = {}

        def fake_exec(base_url, api_key, models, messages):
            captured["system"] = messages[0]["content"]
            captured["user"] = messages[1]["content"]
            return json.dumps(FB_JSON), "ag/gemini-4-hydrogen-medium"

        with patch.multiple(generator, detect_router_base_url=lambda: "http://x/v1", execute_chat_completion=fake_exec):
            refine_post(
                "Bài viết phân tích dài dòng nói chung chung về công nghệ mới.",
                ["Độ bám tin gốc Cosine đạt 64.0/100"],
                platform="facebook",
                title="NVIDIA ra mắt chip Blackwell B200",
                summary="Jensen Huang công bố kiến trúc Blackwell B200 tăng tốc AI gấp 4 lần.",
                style="trend",
                current_cosine_score=64.0,
            )
        assert "85-130 từ" in captured["system"]
        assert "64.0/100" in captured["user"]
        assert "Blackwell" in captured["user"]

    def test_curator_classifier_flags_sub_85_cosine_instead_of_marking_passed(self):
        from app.components.curator import _classify_checklist_with_scores

        checklist = [
            "Hook mở đầu hoàn hảo!",
            "Bám sát chủ đề chính của bài báo.",
            "Độ dài lý tưởng cho Facebook (177 từ), tối ưu tỷ lệ đọc hết (Dwell Time).",
            "Kêu gọi tương tác rõ ràng.",
        ]
        breakdown = {
            "hook_score": 100.0,
            "trend_similarity_score": 64.0,
            "pacing_score": 100.0,
            "cta_score": 100.0,
        }
        metrics = {"cosine_raw": 0.401}
        source = "NVIDIA ra mắt chip Blackwell B200 tại hội nghị GTC 2026"
        post = "Thị trường công nghệ hôm nay có nhiều biến động lớn."

        flaws, passed, missing = _classify_checklist_with_scores(
            checklist, breakdown, metrics, source, post, platform="facebook"
        )
        assert any("Cosine đạt 64.0/100" in f for f in flaws)
        assert not any("Bám sát chủ đề chính" in p for p in passed)
        assert len(missing) > 0

        # Ensure <50 cosine does not produce duplicate cosine flaw lines and respects threads length hint
        low_checklist = ["Bài viết hơi xa rời các từ khóa cốt lõi của bài báo nguồn."]
        low_breakdown = {**breakdown, "trend_similarity_score": 40.0}
        low_flaws, _, _ = _classify_checklist_with_scores(
            low_checklist, low_breakdown, {"cosine_raw": 0.25}, "AI chip mới", "AI chip mới rất hay", platform="threads"
        )
        assert len(low_flaws) == 1
        assert "45-70 từ (Threads)" in low_flaws[0]


class TestParserEdgeCases:
    @pytest.mark.parametrize(
        "raw",
        ["", "   ", "not json at all", "{", "[]", "null", "{'hook': 'a', 'body': 'b', 'cta': 'c?',}"],
    )
    def test_never_crashes(self, raw):
        res = self_healing_json_parser(raw, "facebook")
        assert isinstance(res, dict)
        assert isinstance(res.get("hashtags", []), list)

    def test_trailing_comma(self):
        res = self_healing_json_parser('{"hook": "H", "body": "B", "cta": "C?", "hashtags": ["#a"],}', "threads")
        assert res["hook"] == "H"
        assert res["full_post"]
