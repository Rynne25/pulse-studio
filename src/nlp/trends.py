"""Chuẩn hóa văn bản, trích xuất từ khóa TF-IDF N-grams (1, 3) & phân tích sắc thái (M1)."""

from collections import Counter
import math
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

VIETNAMESE_STOPWORDS: Set[str] = {
    "và", "của", "cho", "với", "trong", "tại", "từ", "đến", "tới", "về", "như", "theo",
    "sau", "trước", "khi", "do", "bởi", "vì", "để", "mà", "thì", "hay", "hoặc", "cùng",
    "qua", "vào", "ra", "lên", "xuống", "ở", "nhưng", "nếu", "tuy", "dù", "bằng", "giữa",
    "trên", "dưới", "ngoài", "bên", "cạnh", "nên", "vậy", "song", "rằng", "nhờ", "dựa",
    "sang", "đi", "lại", "tuy nhiên", "vì vậy", "cho nên", "mặc dù", "nhiên", "mặc",
    "này", "đây", "đó", "kia", "ấy", "nọ", "người", "các", "những", "mỗi", "mọi", "vài",
    "cả", "tất", "nhiều", "ít", "hơn", "kém", "nhất", "một", "hai", "ba", "bốn", "năm",
    "sáu", "bảy", "tám", "chín", "mười", "trăm", "nghìn", "gì", "sao", "nào", "đâu",
    "nơi", "họ", "tôi", "mình", "chúng", "ta", "nhau", "tự", "riêng", "chung", "thế",
    "đã", "đang", "sẽ", "vừa", "mới", "sắp", "cũng", "đều", "vẫn", "còn", "chỉ", "rất",
    "quá", "lắm", "khá", "hơi", "chưa", "không", "chẳng", "đừng", "hãy", "cứ", "được",
    "bị", "có", "là", "phải", "cần", "thể", "khiến", "làm", "gây", "nói", "biết", "thấy",
    "xem", "từng", "luôn", "ngay", "thường", "xong", "rồi", "thêm", "bớt", "hết", "vốn",
    "việc", "sự", "án", "phí", "bài", "tin", "ảnh", "clip", "video", "lúc", "ngày",
    "tháng", "giờ", "phút", "tuần", "hôm", "nay", "mai", "sáng", "trưa", "chiều", "tối",
    "đêm", "lần", "cách", "điều", "loại", "mức", "liên", "quan", "chính", "thức", "hiện",
    "thực", "tế", "tình", "hình", "vụ", "lời", "câu", "chữ", "phía", "mặt", "nửa",
    "đáng", "chú", "ý", "mới nhất", "hôm nay", "vừa qua",
}

POSITIVE_WORDS: Set[str] = {
    "tuyệt", "tuyệt vời", "đẹp", "thích", "yêu", "hay", "xịn", "xịn sò", "đỉnh",
    "đỉnh chóp", "ưu đãi", "thắng", "hot", "bùng nổ", "ấn tượng", "mê", "chuẩn",
    "chất", "hào hứng", "vui", "thành công", "tự hào", "xuất sắc", "khen", "được mùa",
    "chúc mừng", "hạnh phúc", "đột phá", "siêu phẩm", "hấp dẫn", "yêu thích", "tinh tế",
}

NEGATIVE_WORDS: Set[str] = {
    "tệ", "xấu", "ghét", "chán", "buồn", "lỗi", "hỏng", "sốc", "bất ngờ", "thất vọng",
    "bức xúc", "tranh cãi", "phốt", "cảnh báo", "nguy hiểm", "chỉ trích", "bê bối",
    "bị bắt", "tai nạn", "phạt", "chê", "giả mạo", "lừa đảo", "sập",
    "khủng hoảng", "đình chỉ", "sa thải", "thảm họa", "bất ổn", "hoang mang",
}

_RE_URL = re.compile(r"https?://\S+|www\.\S+")
_RE_HSPACE = re.compile(r"[ \t]+")
_RE_NL = re.compile(r"\n{3,}")
_RE_WORD = re.compile(r"\w+")
_RE_TOKEN = re.compile(r"(?u)\b\w\w+\b")
_RE_ACRONYM = re.compile(r"\b[A-Za-z0-9]{2,}\b")


def clean_text(text: str) -> str:
    """Loại bỏ URL, chuẩn hóa Unicode NFC và thu gọn khoảng trắng thừa."""
    if not isinstance(text, str):
        return ""
    cleaned = _RE_HSPACE.sub(" ", unicodedata.normalize("NFC", _RE_URL.sub("", text)))
    return _RE_NL.sub("\n\n", cleaned).strip()


def compute_tfidf(
    docs: Sequence[str],
    stop_words: Iterable[str] = (),
    ngram_range: Tuple[int, int] = (1, 2),
    max_features: Optional[int] = None,
    sublinear_tf: bool = False,
) -> Tuple[List[str], List[Dict[int, float]]]:
    """Pure-Python TF-IDF (smooth_idf=True, L2 norm) tương đương 1:1 sklearn TfidfVectorizer."""
    stop_set = set(stop_words)
    min_n, max_n = ngram_range
    n_docs = len(docs)
    doc_tfs: List[Counter[str]] = []
    total_tf: Counter[str] = Counter()
    df: Counter[str] = Counter()
    findall = _RE_TOKEN.findall

    for doc in docs:
        tokens = [w for w in findall(doc.lower()) if w not in stop_set]
        counts: Counter[str] = Counter(tokens) if min_n == 1 else Counter()
        if max_n >= 2 and len(tokens) >= 2:
            if min_n <= 2:
                counts.update(f"{a} {b}" for a, b in zip(tokens, tokens[1:]))
            if max_n >= 3 and len(tokens) >= 3:
                counts.update(f"{a} {b} {c}" for a, b, c in zip(tokens, tokens[1:], tokens[2:]))
        doc_tfs.append(counts)
        total_tf.update(counts)
        df.update(counts.keys())

    if not total_tf:
        return [], [{} for _ in docs]

    vocab = sorted(sorted(total_tf, key=lambda t: (-total_tf[t], t))[:max_features]) if (max_features is not None and len(total_tf) > max_features) else sorted(total_tf)
    term_to_idx = {t: i for i, t in enumerate(vocab)}
    log = math.log
    sqrt = math.sqrt
    idf = {t: log((n_docs + 1) / (df[t] + 1)) + 1.0 for t in vocab}

    vectors: List[Dict[int, float]] = []
    for counts in doc_tfs:
        if sublinear_tf:
            raw = {term_to_idx[t]: (1.0 if c == 1 else 1.0 + log(c)) * idf[t] for t, c in counts.items() if t in term_to_idx}
        else:
            raw = {term_to_idx[t]: c * idf[t] for t, c in counts.items() if t in term_to_idx}
        sq = sum(v * v for v in raw.values())
        if sq > 0.0:
            inv = 1.0 / sqrt(sq)
            vectors.append({k: v * inv for k, v in raw.items()})
        else:
            vectors.append({})
    return vocab, vectors


def extract_trending_topics(articles: List[Dict[str, Any]], top_n: int = 8) -> Dict[str, Any]:
    """Trích xuất top từ khóa TF-IDF (1, 3) & phân tích sắc thái dư luận (tổng 100%)."""
    empty_res = {
        "keywords": [],
        "sentiment": {"positive": 50.0, "neutral": 50.0, "negative": 0.0},
        "overall_tone": "Chưa có dữ liệu",
    }
    if not articles:
        return empty_res

    docs = [
        full
        for art in articles
        if (full := f"{clean_text(str(art.get('title', '') or ''))} {clean_text(str(art.get('summary', '') or ''))}".strip())
        and _RE_WORD.search(full)
    ]
    if not docs:
        return empty_res

    keywords: List[Tuple[str, float]] = []
    if top_n > 0:
        acronyms = {
            tok.lower()
            for doc in docs
            for tok in _RE_ACRONYM.findall(doc)
            if sum(1 for ch in tok if ch.isupper()) >= 2
        }
        vocab, vecs = compute_tfidf(docs, VIETNAMESE_STOPWORDS, ngram_range=(1, 3), max_features=300, sublinear_tf=True)
        if vocab:
            inv_n = 1.0 / len(docs)
            means = [0.0] * len(vocab)
            for vec in vecs:
                for idx, val in vec.items():
                    means[idx] += val * inv_n
            scored: List[Tuple[str, float]] = []
            for idx, term in enumerate(vocab):
                parts = term.split()
                if not parts or all(p.isdigit() for p in parts):
                    continue
                if len(parts) >= 2:
                    weight = 2.5 if len(parts) >= 3 else 2.0
                elif term in acronyms:
                    weight = 1.0
                else:
                    continue
                score = min(100.0, round(means[idx] * weight * 100.0, 1))
                if score > 0.0:
                    scored.append((term, score))
            scored.sort(key=lambda item: item[1], reverse=True)
            keywords = scored[:top_n]

    corpus_lower = " ".join(docs).lower()
    pos_cnt = sum(corpus_lower.count(w) for w in POSITIVE_WORDS)
    neg_cnt = sum(corpus_lower.count(w) for w in NEGATIVE_WORDS)
    if pos_cnt + neg_cnt == 0:
        sentiment = {"positive": 50.0, "neutral": 50.0, "negative": 0.0}
        overall_tone = "Sôi động / Thu hút tương tác cao"
    else:
        total = pos_cnt + neg_cnt + max(2.0, (pos_cnt + neg_cnt) * 0.5)
        pos_pct = round((pos_cnt / total) * 100, 1)
        neg_pct = round((neg_cnt / total) * 100, 1)
        sentiment = {"positive": pos_pct, "neutral": round(100.0 - pos_pct - neg_pct, 1), "negative": neg_pct}
        overall_tone = (
            "Tích cực / Hào hứng đón nhận" if pos_pct > 60.0
            else ("Nóng bỏng / Nhiều tranh cãi trái chiều" if neg_pct > 30.0 else "Sôi động / Thu hút tương tác cao")
        )
    return {"keywords": keywords, "sentiment": sentiment, "overall_tone": overall_tone}
