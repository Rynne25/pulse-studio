"""Parity & performance verification tests for refactor/poteto-v2 (1:1 sklearn math + zero heavy runtime imports)."""

import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ai import generator
from src.eval.scorer import VIETNAMESE_STOPWORDS as SCORER_STOPWORDS, PostViralEvaluator
from src.nlp.trends import VIETNAMESE_STOPWORDS as TREND_STOPWORDS, compute_tfidf
from src.rss import scraper


def test_zero_heavy_runtime_imports_in_fresh_process():
    """Importing scorer, trends, and charts must never load sklearn, numpy, altair, or pandas."""
    code = (
        "import sys; sys.path.insert(0, r'" + str(PROJECT_ROOT) + "'); "
        "import src.eval.scorer, src.nlp.trends, app.components.charts; "
        "heavy = [m for m in ('sklearn', 'numpy', 'altair', 'pandas') if m in sys.modules]; "
        "assert not heavy, f'Unexpected heavy modules loaded: {heavy}'; print('OK')"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True).strip()
    assert out == "OK"


@pytest.mark.parametrize(
    "text_a,text_b",
    [
        (
            "OpenAI ra mắt mô hình AI mới cho doanh nghiệp Việt Nam giúp tối ưu chi phí vận hành",
            "Sốc! Tại sao OpenAI vừa tung mô hình AI mới cho doanh nghiệp Việt Nam để tối ưu chi phí?",
        ),
        (
            "Giá vàng SJC tăng mạnh phiên sáng nay tại Hà Nội và TP.HCM, vượt mốc 92 triệu đồng/lượng.",
            "Giá vàng SJC hôm nay bất ngờ vượt 92 triệu đồng/lượng tại Hà Nội! Nhà đầu tư nghĩ sao?",
        ),
        ("Nội dung hoàn toàn giống nhau 100% để kiểm tra cosine bằng 1.", "Nội dung hoàn toàn giống nhau 100% để kiểm tra cosine bằng 1."),
        ("Trí tuệ nhân tạo điện toán đám mây", "Ẩm thực đường phố phở bò bún chả"),
        ("là của và những các có được", "trong cho với đã khi tại"),
    ],
)
def test_cosine_similarity_exact_parity_with_sklearn(text_a: str, text_b: str):
    """Pure-Python scorer Cosine must match sklearn TfidfVectorizer + cosine_similarity within 1e-6."""
    sklearn_text = pytest.importorskip("sklearn.feature_extraction.text")
    sklearn_pw = pytest.importorskip("sklearn.metrics.pairwise")

    ev = PostViralEvaluator()
    pure_res = ev.calculate_trend_similarity(text_a, text_b)

    vec = sklearn_text.TfidfVectorizer(ngram_range=(1, 2), stop_words=SCORER_STOPWORDS, max_features=200)
    try:
        mat = vec.fit_transform([text_a, text_b])
        sk_cos = float(sklearn_pw.cosine_similarity(mat[0:1], mat[1:2])[0][0])
    except ValueError:
        sk_cos = 0.0

    assert abs(pure_res["cosine_raw"] - round(sk_cos, 3)) <= 1e-6
    assert pure_res["score"] == round(min(100.0, max(0.0, sk_cos * 160.0)), 1)


def test_sublinear_tfidf_exact_parity_with_sklearn():
    """Pure-Python sublinear TF-IDF (1, 3) must match sklearn matrix values within 1e-6."""
    sklearn_text = pytest.importorskip("sklearn.feature_extraction.text")

    docs = [
        "AI tạo sinh và kinh tế số bùng nổ tại Việt Nam; kinh tế số tăng trưởng mạnh kinh tế số",
        "Doanh nghiệp công nghệ đẩy mạnh chuyển đổi số và tối ưu dữ liệu lớn chuyển đổi số",
        "Trí tuệ nhân tạo giúp tăng tốc tự động hóa quy trình thương mại điện tử AI tạo sinh",
    ]
    vocab, vecs = compute_tfidf(docs, TREND_STOPWORDS, ngram_range=(1, 3), max_features=300, sublinear_tf=True)

    sk_vec = sklearn_text.TfidfVectorizer(
        ngram_range=(1, 3), stop_words=list(TREND_STOPWORDS), sublinear_tf=True, max_features=300
    )
    sk_mat = sk_vec.fit_transform(docs)
    sk_vocab = list(sk_vec.get_feature_names_out())

    assert vocab == sk_vocab
    for row_idx, sparse_row in enumerate(vecs):
        sk_row = sk_mat[row_idx].toarray().ravel()
        for col_idx in range(len(vocab)):
            assert abs(sparse_row.get(col_idx, 0.0) - float(sk_row[col_idx])) < 1e-6


def test_rss_ttl_cache_and_parallel_fetch():
    """Second RSS fetch hits TTL cache with 0 HTTP calls; parallel fetch returns all 4 topics."""
    sample_rss = (
        b'<?xml version="1.0" encoding="UTF-8"?><rss><channel>'
        b"<item><title>Cong nghe AI tao sinh dot pha tai Viet Nam 2026</title>"
        b"<description>Tom tat chi tiet ve xu huong cong nghe AI moi nhat.</description>"
        b"<link>https://example.com/1</link></item></channel></rss>"
    )
    mock_resp = MagicMock(status_code=200, content=sample_rss)
    scraper.clear_rss_cache()

    with patch.object(scraper._SESSION, "get", return_value=mock_resp) as mock_get:
        first = scraper.fetch_trending_news("CongNghe", limit=5, use_cache=True)
        second = scraper.fetch_trending_news("CongNghe", limit=5, use_cache=True)
        assert len(first) == 1 and first == second
        assert mock_get.call_count == 1

        # Mutating returned copy must not corrupt cache
        first[0]["title"] = "MUTATED"
        third = scraper.fetch_trending_news("CongNghe", limit=5, use_cache=True)
        assert third[0]["title"] != "MUTATED"
        assert mock_get.call_count == 1

        all_cats = scraper.fetch_all_categories_parallel(limit=5, use_cache=True)
        assert set(all_cats.keys()) == set(scraper.RSS_CONFIG.keys())
        # CongNghe was cached, so only the 3 remaining topics triggered HTTP GET
        assert mock_get.call_count == 4

    scraper.clear_rss_cache()


def test_router_url_cached_skips_redundant_probe_and_resets_on_conn_error(monkeypatch):
    """detect_router_base_url skips TCP _probe_url when cached; ConnectionError invalidates cache."""
    monkeypatch.delenv("ROUTER_BASE_URL", raising=False)
    monkeypatch.setattr(generator, "_CACHED_ROUTER_BASE_URL", "http://127.0.0.1:20128/v1")

    with patch.object(generator, "_probe_url") as mock_probe:
        assert generator.detect_router_base_url() == "http://127.0.0.1:20128/v1"
        assert mock_probe.call_count == 0

    import requests as _req

    with patch.object(generator._SESSION, "post", side_effect=_req.exceptions.ConnectionError("refused")):
        with pytest.raises(RuntimeError, match="Lỗi kết nối"):
            generator.execute_chat_completion("http://127.0.0.1:20128/v1", "", ["m1"], [{"role": "user", "content": "hi"}])
    assert generator._CACHED_ROUTER_BASE_URL is None


def test_app_entrypoint_syspath_when_app_dir_is_first():
    """Simulate `streamlit run app/app.py` where app/ is sys.path[0] while project root is later in sys.path."""
    code = (
        "import pathlib, sys\n"
        "root = pathlib.Path(r'd:\\pulse-studio').resolve()\n"
        "sys.path.insert(0, str(root))\n"
        "sys.path.insert(0, str(root / 'app'))\n"
        "# Execute app/app.py top-level import block\n"
        "src = (root / 'app' / 'app.py').read_text(encoding='utf-8').split('def main()')[0]\n"
        "exec(compile(src, str(root / 'app' / 'app.py'), 'exec'), {'__file__': str(root / 'app' / 'app.py')})\n"
        "print('OK')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Streamlit entrypoint import failed: {proc.stderr}"
    assert "OK" in proc.stdout


def test_all_component_css_classes_exist_in_styles():
    """Every non-iframe CSS class rendered by app/components/*.py must be defined in styles.py."""
    import pathlib, re

    root = pathlib.Path(__file__).resolve().parent.parent
    css = (root / "app" / "components" / "styles.py").read_text(encoding="utf-8")
    defined = set(re.findall(r"\.([a-zA-Z_-][a-zA-Z0-9_-]*)", css))
    for name in ("header.py", "editor.py", "curator.py", "charts.py", "utils.py"):
        txt = (root / "app" / "components" / name).read_text(encoding="utf-8")
        # Strip self-contained iframe HTML helper functions & <!DOCTYPE documents
        non_iframe = txt.split("def _render_interactive_social_preview")[0].split("<!DOCTYPE")[0]
        if name == "editor.py" and "def render_post_editor_panel" in txt:
            non_iframe += "\n" + txt.split("def render_post_editor_panel", 1)[1]
        used = {
            tok
            for m in re.findall(r'class="([^"]+)"', non_iframe)
            for tok in m.split()
            if "{" not in tok
        }
        missing = sorted(used - defined)
        assert not missing, f"{name} references undefined CSS classes: {missing}"


def test_full_v1_v2_click_flow_in_apptest(tmp_path, monkeypatch):
    """Click real v1 generate and v2 refine buttons in AppTest; assert zero StreamlitAPIException."""
    import pathlib
    from streamlit.testing.v1 import AppTest
    from app.components import curator as curator_mod

    app_path = str(pathlib.Path(__file__).resolve().parent.parent / "app" / "app.py")
    monkeypatch.setattr(curator_mod, "EXPERIMENT_HISTORY_PATH", tmp_path / "exp_hist.json")
    sample_articles = [
        {
            "title": "Chip AI thế hệ mới bùng nổ hiệu năng tăng trưởng 300%",
            "summary": "Thị trường bán dẫn công nghệ AI bùng nổ mạnh mẽ với hiệu năng vượt trội năm 2026.",
            "link": "https://vnexpress.net/sample-ai",
            "published_at": "Wed, 09 Dec 2026 09:00:00 +0700",
            "source": "VnExpress",
            "thumbnail_url": "https://example.com/thumb.jpg",
        }
    ]
    v1_mock = {
        "hook": "Chip AI thế hệ mới vừa ra mắt với con số 300%?",
        "body": "Thị trường bán dẫn công nghệ AI đang bùng nổ mạnh mẽ với hiệu năng vượt trội năm 2026.",
        "cta": "Bạn nghĩ sao về bước nhảy vọt này? Bình luận ngay bên dưới!",
        "hashtags": ["#AI", "#CongNghe"],
        "full_post": "Chip AI thế hệ mới vừa ra mắt với con số 300%?\n\nThị trường bán dẫn công nghệ AI đang bùng nổ mạnh mẽ với hiệu năng vượt trội năm 2026.\n\nBạn nghĩ sao về bước nhảy vọt này? Bình luận ngay bên dưới!",
        "platform": "facebook",
    }
    v2_mock = {
        "hook": "Bí mật đằng sau cú nhảy vọt 300% hiệu năng chip AI thế hệ mới 2026 là gì?",
        "body": "Thị trường bán dẫn công nghệ AI bùng nổ mạnh mẽ với hiệu năng vượt trội chưa từng có. Các chuyên gia nhận định dòng chip AI thế hệ mới đang tái định hình toàn bộ hạ tầng điện toán và mở ra làn sóng ứng dụng thực chiến cho doanh nghiệp Việt trong năm 2026. Doanh nghiệp nào sớm nắm bắt xu hướng bán dẫn AI này sẽ tạo lợi thế dẫn đầu rõ rệt về tốc độ lẫn chi phí vận hành.",
        "cta": "Theo bạn chip AI thế hệ mới sẽ thay đổi ngành nào đầu tiên? Hãy để lại bình luận chia sẻ góc nhìn của bạn ngay bên dưới!",
        "hashtags": ["#ChipAI", "#BanDan"],
        "full_post": "Bí mật đằng sau cú nhảy vọt 300% hiệu năng chip AI thế hệ mới 2026 là gì?\n\nThị trường bán dẫn công nghệ AI bùng nổ mạnh mẽ với hiệu năng vượt trội chưa từng có. Các chuyên gia nhận định dòng chip AI thế hệ mới đang tái định hình toàn bộ hạ tầng điện toán và mở ra làn sóng ứng dụng thực chiến cho doanh nghiệp Việt trong năm 2026. Doanh nghiệp nào sớm nắm bắt xu hướng bán dẫn AI này sẽ tạo lợi thế dẫn đầu rõ rệt về tốc độ lẫn chi phí vận hành.\n\nTheo bạn chip AI thế hệ mới sẽ thay đổi ngành nào đầu tiên? Hãy để lại bình luận chia sẻ góc nhìn của bạn ngay bên dưới!",
        "platform": "facebook",
    }
    with (
        patch("app.components.editor.fetch_trending_news", return_value=sample_articles),
        patch("app.components.editor.generate_social_post", return_value=v1_mock),
        patch("app.components.curator.refine_post", return_value=v2_mock),
    ):
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        assert not at.exception, f"Initial render raised: {at.exception}"

        at.button(key="btn_script_action").click().run()
        assert not at.exception, f"Generate v1 raised: {at.exception}"
        assert at.session_state["v1_post"] is not None
        assert at.session_state["v1_eval"]["overall_score"] > 0

        at.button(key="btn_refine_v2").click().run()
        assert not at.exception, f"Refine v2 raised: {at.exception}"
        assert at.session_state["v2_post"] is not None
        assert at.session_state["v2_eval"]["overall_score"] >= at.session_state["v1_eval"]["overall_score"]
        assert len(curator_mod.load_experiment_history()) == 1


def test_style_preserved_from_editor_through_v2_refine(tmp_path, monkeypatch):
    """Selecting 'deep' or 'brief' in Tab 2 must be forwarded verbatim to generate_social_post AND refine_post."""
    import pathlib
    from streamlit.testing.v1 import AppTest
    from app.components import curator as curator_mod

    app_path = str(pathlib.Path(__file__).resolve().parent.parent / "app" / "app.py")
    monkeypatch.setattr(curator_mod, "EXPERIMENT_HISTORY_PATH", tmp_path / "exp_style.json")
    sample_articles = [
        {
            "title": "Intel tung CPU 52 nhân cache 288 MB cạnh tranh trực diện AMD",
            "summary": "Kiến trúc CPU mới của Intel tối ưu cho AI và hiệu năng đa luồng.",
            "link": "https://genk.vn/intel-cpu",
            "published_at": "Wed, 09 Dec 2026 15:31:00 +0700",
            "source": "GenK",
            "thumbnail_url": "https://example.com/intel.jpg",
        }
    ]
    captured_styles = {}

    def fake_gen(title, summary, platform="facebook", style="trend"):
        captured_styles["v1"] = style
        return {
            "hook": "Tại sao Intel tung CPU 52 nhân?",
            "body": "Kiến trúc CPU 52 nhân cache 288 MB của Intel mở ra cuộc đua mới.",
            "cta": "Quan điểm của bạn thế nào?",
            "hashtags": ["#Intel"],
            "full_post": "Tại sao Intel tung CPU 52 nhân?\n\nKiến trúc CPU 52 nhân cache 288 MB của Intel mở ra cuộc đua mới.\n\nQuan điểm của bạn thế nào?",
            "platform": platform,
            "style": style,
        }

    def fake_refine(*args, **kwargs):
        captured_styles["v2"] = kwargs.get("style")
        return {
            "hook": "Tại sao Intel tung CPU 52 nhân cache 288 MB cạnh tranh AMD?",
            "body": "Kiến trúc CPU 52 nhân cache 288 MB của Intel tối ưu trực diện cho tải AI và hiệu năng đa luồng, phản ánh bước ngoặt chiến lược trong thị trường bán dẫn toàn cầu.",
            "cta": "Theo bạn kiến trúc mới của Intel có đủ sức giành lại thị phần? Bình luận quan điểm bên dưới!",
            "hashtags": ["#Intel", "#CPU"],
            "full_post": "Tại sao Intel tung CPU 52 nhân cache 288 MB cạnh tranh AMD?\n\nKiến trúc CPU 52 nhân cache 288 MB của Intel tối ưu trực diện cho tải AI và hiệu năng đa luồng, phản ánh bước ngoặt chiến lược trong thị trường bán dẫn toàn cầu.\n\nTheo bạn kiến trúc mới của Intel có đủ sức giành lại thị phần? Bình luận quan điểm bên dưới!",
            "platform": kwargs.get("platform", "facebook"),
            "style": "optimized",
            "writing_style": kwargs.get("style"),
        }

    with (
        patch("app.components.editor.fetch_trending_news", return_value=sample_articles),
        patch("app.components.editor.generate_social_post", side_effect=fake_gen),
        patch("app.components.curator.refine_post", side_effect=fake_refine),
    ):
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        at.selectbox(key="social_style").select("deep").run()
        at.button(key="btn_script_action").click().run()
        assert not at.exception
        at.button(key="btn_refine_v2").click().run()
        assert not at.exception
        assert captured_styles == {"v1": "deep", "v2": "deep"}


def test_tab1_quick_pick_and_reader_sync_without_snapback():
    """Selecting article #2 in Tab 1 updates reader card and Tab 2 source quote without snapping back to #1."""
    import pathlib
    from streamlit.testing.v1 import AppTest

    app_path = str(pathlib.Path(__file__).resolve().parent.parent / "app" / "app.py")
    articles = [
        {
            "title": "Bài báo số 1 TSMC chip 1nm",
            "summary": "Tóm tắt bài 1 TSMC.",
            "link": "https://genk.vn/tsmc",
            "published_at": "Wed, 09 Dec 2026 17:22:00 +0700",
            "source": "GenK",
            "thumbnail_url": "https://example.com/tsmc.jpg",
        },
        {
            "title": "Bài báo số 2 Intel CPU 52 nhân",
            "summary": "Tóm tắt bài 2 Intel 52 nhân cache 288 MB.",
            "link": "https://genk.vn/intel",
            "published_at": "Wed, 09 Dec 2026 15:31:00 +0700",
            "source": "GenK",
            "thumbnail_url": "https://example.com/intel.jpg",
        },
    ]
    with patch("app.components.editor.fetch_trending_news", return_value=articles):
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        assert at.session_state["selected_article_idx"] == 0
        at.selectbox(key="quick_pick_CongNghe").select(1).run()
        assert not at.exception
        assert at.session_state["selected_article_idx"] == 1
        assert any("Tin nguồn #2" in m.value and "https://example.com/intel.jpg" in m.value for m in at.markdown)


def test_deep_style_low_cosine_never_shrinks_length_rules():
    """Low Cosine on style='deep' must keep 160-220 word analytical length instead of shrinking to 85-130."""
    import json
    from unittest.mock import patch
    import src.ai.generator as gen
    from app.components.curator import _classify_checklist_with_scores

    captured = {}

    def fake_exec(base_url, api_key, models, messages):
        captured["system"] = messages[0]["content"]
        captured["user"] = messages[1]["content"]
        return json.dumps({
            "hook": "Tại sao áp lực nghề nghiệp trong giới nghệ thuật bị bỏ qua?",
            "body": "Đoạn phân tích chuyên sâu giữ nguyên dữ kiện tin gốc.",
            "cta": "Theo bạn ngành sáng tạo cần cơ chế bảo vệ nào? Bình luận quan điểm!",
            "hashtags": ["#PhanTich"],
            "full_post": "Tại sao áp lực nghề nghiệp trong giới nghệ thuật bị bỏ qua?\n\nĐoạn phân tích chuyên sâu giữ nguyên dữ kiện tin gốc.\n\nTheo bạn ngành sáng tạo cần cơ chế bảo vệ nào? Bình luận quan điểm!",
        }), "ag/gemini-4-hydrogen-medium"

    with patch.multiple(gen, detect_router_base_url=lambda: "http://x/v1", execute_chat_completion=fake_exec):
        gen.refine_post(
            "Bài nháp phân tích dài",
            ["Cosine thấp"],
            platform="facebook",
            title="TSMC mở rộng tiến trình chip 1 nm",
            summary="TSMC đầu tư tiến trình A10 tích hợp 1000 tỷ bóng bán dẫn.",
            style="deep",
            current_cosine_score=52.0,
        )
    assert "160-220 từ" in captured["system"]
    assert "85-130 từ" not in captured["system"]
    assert "TUYỆT ĐỐI KHÔNG rút gọn dưới 155 từ" in captured["system"]

    with patch.multiple(gen, detect_router_base_url=lambda: "http://x/v1", execute_chat_completion=fake_exec):
        gen.refine_post(
            "Bài nháp Threads phân tích",
            ["Cosine thấp"],
            platform="threads",
            title="TSMC chip 1 nm",
            summary="TSMC mở rộng tiến trình A10.",
            style="deep",
            current_cosine_score=55.0,
        )
    assert "60-85 từ" in captured["system"]
    assert "40-75 từ" not in captured["system"]

    flaws, _, _ = _classify_checklist_with_scores(
        ["Bám sát chủ đề chính của bài báo."],
        {"trend_similarity_score": 58.0},
        {"cosine_raw": 0.24},
        source_text="TSMC chip 1 nm tiến trình A10",
        content="Góc nhìn tổng quan về ngành bán dẫn.",
        platform="facebook",
        style="deep",
    )
    assert any("160-220 từ" in f for f in flaws)
    assert all("90-130 từ" not in f for f in flaws)


def test_social_preview_enables_dynamic_resize_and_scrolling_when_expanded():
    """Expanding 'Xem thêm' must resize iframe height dynamically and allow scrolling so image never clips."""
    from unittest.mock import patch
    from app.components.editor import _render_interactive_social_preview

    captured = {}

    def fake_html(doc, height=None, scrolling=False):
        captured["doc"] = doc
        captured["height"] = height
        captured["scrolling"] = scrolling

    long_post = "\n\n".join(
        [f"Đoạn phân tích chuyên sâu số {i} bàn về bối cảnh, nguyên nhân, cơ chế vận hành và tác động dài hạn." for i in range(1, 7)]
    )
    with patch("app.components.editor.components.html", side_effect=fake_html):
        _render_interactive_social_preview(long_post, "facebook", ["#PhanTich"], "https://example.com/pic.jpg")

    assert captured["scrolling"] is True
    assert "syncHeight" in captured["doc"]
    assert "window.frameElement" in captured["doc"]
    assert "stElementContainer" in captured["doc"]
    assert "ResizeObserver" in captured["doc"]
    assert 'referrerpolicy="no-referrer"' in captured["doc"]
    import re
    actions_match = re.search(r'<div class="actions">.*?</div>', captured["doc"])
    assert actions_match is not None
    actions_html = actions_match.group(0)
    assert not re.search(r"\d", actions_html)
    assert ">🤍</button>" in actions_html
    assert ">💬</button>" in actions_html
    assert ">↗️</button>" in actions_html

