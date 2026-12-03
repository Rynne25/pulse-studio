"""UI sanity tests: import/syntax, offline AppTest render, charts, zero legacy code."""

import ast
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

APP_FILES = sorted((PROJECT_ROOT / "app").rglob("*.py"))
SRC_FILES = sorted((PROJECT_ROOT / "src").rglob("*.py"))
FORBIDDEN = ("lightgbm", "joblib", "edge_tts", "PIL", "src.video", "src.simulation", "muse_integration")


def _imports(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("path", APP_FILES + SRC_FILES, ids=lambda p: p.name)
def test_syntax_and_no_legacy_imports(path):
    imports = _imports(path)
    for name in imports:
        assert not any(name == f or name.startswith(f + ".") for f in FORBIDDEN), f"{path.name} imports {name}"


def test_legacy_modules_removed():
    removed = (
        "src/video",
        "src/simulation",
        "src/models",
        "src/preprocessing",
        "src/scraper",
        "models_saved",
        "docs/architecture.html",
    )
    for rel in removed:
        assert not (PROJECT_ROOT / rel).exists(), rel


def test_codebase_has_no_legacy_video_or_argon_text():
    for path in APP_FILES + SRC_FILES:
        text = path.read_text(encoding="utf-8").lower()
        assert "tiktok" not in text and "argon" not in text, path.name


def test_components_import():
    import importlib

    for mod in (
        "app.components.charts",
        "app.components.curator",
        "app.components.editor",
        "app.components.header",
        "app.components.styles",
        "app.components.utils",
    ):
        importlib.import_module(mod)


def test_charts_build_valid_specs():
    from app.components.charts import (
        build_keywords_bar_chart,
        build_keywords_bi_html,
        build_sentiment_donut_chart,
        build_sentiment_bi_html,
        build_radial_gauge_html,
        build_radar_svg_html,
        build_four_pillars_html,
        build_four_pillars_altair,
        build_experiment_trend_altair,
    )

    kw_chart = build_keywords_bar_chart([("ai", 24.5), ("congnghe", 18.2)])
    assert kw_chart is not None and kw_chart.to_dict() is not None

    kw_bi = build_keywords_bi_html([("công nghệ", 13.2), ("việt nam", 10.3)])
    assert "DATA" in kw_bi and "13.2" in kw_bi

    donut = build_sentiment_donut_chart({"positive": 60.0, "neutral": 30.0, "negative": 10.0})
    assert donut is not None and donut.to_dict() is not None

    senti_bi = build_sentiment_bi_html({"positive": 60.0, "neutral": 30.0, "negative": 10.0})
    assert "SLICES" in senti_bi and "60.0" in senti_bi

    gauge_html = build_radial_gauge_html(88.5, "S", "SIÊU TIỀM NĂNG", "#10B981", "v2 · ĐÃ TỐI ƯU")
    assert "88.5" in gauge_html and "HẠNG S" in gauge_html

    b1 = {"hook_score": 70, "trend_similarity_score": 75, "pacing_score": 68, "cta_score": 65}
    b2 = {"hook_score": 92, "trend_similarity_score": 95, "pacing_score": 88, "cta_score": 90}
    radar_svg = build_radar_svg_html(b2, breakdown_v1=b1)
    assert "<svg" in radar_svg and "polygon" in radar_svg

    pillars_html = build_four_pillars_html(b2, breakdown_v1=b1)
    assert "pillar-list" in pillars_html and "+22đ" in pillars_html

    pillars_chart = build_four_pillars_altair(b2, breakdown_v1=b1)
    assert pillars_chart is not None and pillars_chart.to_dict() is not None

    history = [
        {"timestamp": "10:00", "score_v1": 72.0, "score_v2": 88.0},
        {"timestamp": "10:05", "score_v1": 75.0, "score_v2": 91.0},
    ]
    trend_chart = build_experiment_trend_altair(history)
    assert trend_chart is not None and trend_chart.to_dict() is not None


def test_initial_render_offline():
    from streamlit.testing.v1 import AppTest

    with patch("src.rss.scraper.fetch_trending_news", return_value=[]), \
         patch("app.components.editor.fetch_trending_news", return_value=[]):
        at = AppTest.from_file(str(PROJECT_ROOT / "app" / "app.py"), default_timeout=60)
        at.run()
    assert len(at.exception) == 0, [e.message for e in at.exception]
    rendered_markup = "\n".join(element.value for element in at.markdown)
    assert "© 2026" not in rendered_markup
    assert "AI Biên Tập:" not in rendered_markup
    assert "Kiến Trúc:" not in rendered_markup


def test_initial_render_with_mock_articles():
    from streamlit.testing.v1 import AppTest

    sample_articles = [
        {
            "title": "Việt Nam triển khai tuyến cáp quang biển 2.500 km",
            "summary": "Dự án hạ tầng viễn thông trọng điểm giúp tăng dung lượng kết nối quốc tế.",
            "source": "GenK",
            "link": "https://genk.vn/demo-1.chn",
            "published_at": "2026-12-02 10:00",
            "thumbnail_url": "https://genk.vn/thumb.jpg",
        },
        {
            "title": "Chip AI thế hệ mới giảm 40% điện năng tiêu thụ",
            "summary": "Kiến trúc bán dẫn mới tối ưu hiệu suất trung tâm dữ liệu.",
            "source": "GenK",
            "link": "https://genk.vn/demo-2.chn",
            "published_at": "2026-12-02 11:00",
            "thumbnail_url": "",
        },
    ]
    with patch("src.rss.scraper.fetch_trending_news", return_value=sample_articles), \
         patch("app.components.editor.fetch_trending_news", return_value=sample_articles):
        at = AppTest.from_file(str(PROJECT_ROOT / "app" / "app.py"), default_timeout=60)
        at.run()
    assert len(at.exception) == 0, [e.message for e in at.exception]


def test_valid_http_url_helper():
    from app.components.utils import is_valid_http_url

    assert is_valid_http_url("https://genk.vn/news.jpg")
    assert is_valid_http_url("http://example.com/photo.png")
    assert not is_valid_http_url("")
    assert not is_valid_http_url("ftp://example.com/file.txt")


def test_draft_score_stays_pinned_when_topic_changes():
    from streamlit.testing.v1 import AppTest

    tech_articles = [
        {
            "title": "Việt Nam sắp có tuyến cáp quang biển 2.500 km hơn 10.000 tỷ đồng",
            "summary": "Dự án hạ tầng viễn thông trọng điểm kết nối trực tiếp quốc tế.",
            "source": "GenK",
            "link": "https://genk.vn/cable.chn",
            "published_at": "Wed, 02 Dec 2026 06:15:00 +0700",
            "thumbnail_url": "",
        }
    ]
    life_articles = [
        {
            "title": "EVNHCMC tăng cường phòng ngừa cháy nổ trong sử dụng điện",
            "summary": "Ngành điện lực kiểm tra an toàn lưới điện mùa nắng nóng.",
            "source": "Tuổi Trẻ",
            "link": "https://tuoitre.vn/evn.htm",
            "published_at": "Wed, 02 Dec 2026 06:54:00 +0000",
            "thumbnail_url": "",
        }
    ]
    v1_res = {
        "hook": "Bất ngờ tuyến cáp quang biển 2.500 km 10.000 tỷ đồng?",
        "body": "Dự án hạ tầng viễn thông trọng điểm kết nối trực tiếp quốc tế với quy mô 2.500 km.",
        "cta": "Bạn nghĩ sao về bước tiến hạ tầng này, bình luận chia sẻ ý kiến?",
        "hashtags": ["#tintuc", "#capquang"],
        "full_post": "Bất ngờ tuyến cáp quang biển 2.500 km 10.000 tỷ đồng?\n\nDự án hạ tầng viễn thông trọng điểm kết nối trực tiếp quốc tế với quy mô 2.500 km.\n\nBạn nghĩ sao về bước tiến hạ tầng này, bình luận chia sẻ ý kiến?",
        "platform": "facebook",
        "style": "trend",
        "model_name": "ag/gemini-4-hydrogen-medium",
        "engine_used": "gemini",
    }

    def fake_fetch(topic="CongNghe", limit=10):
        return tech_articles if topic == "CongNghe" else life_articles

    with patch("src.rss.scraper.fetch_trending_news", side_effect=fake_fetch), \
         patch("app.components.editor.fetch_trending_news", side_effect=fake_fetch), \
         patch("app.components.editor.generate_social_post", return_value=dict(v1_res)):
        at = AppTest.from_file(str(PROJECT_ROOT / "app" / "app.py"), default_timeout=60)
        at.run()
        at.button(key="btn_script_action").click().run()
        score_before = float(at.session_state["v1_eval"]["overall_score"])
        assert any(f"{score_before:.1f}" in m.value for m in at.markdown)
        at.session_state["editorial_topic"] = "DoiSong"
        at.run()
        assert not at.exception
        assert at.session_state["active_draft_article"]["title"] == tech_articles[0]["title"]
        assert any(f"{score_before:.1f}" in m.value for m in at.markdown)
