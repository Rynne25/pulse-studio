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
