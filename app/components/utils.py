"""Tiện ích dùng chung: kiểm tra URL, render HTML sạch, bóc tách bài viết và đồng bộ đánh giá v1/v2."""

import re
from typing import Any, Dict, List, Optional, Tuple
import streamlit as st

from src.eval.scorer import evaluate_post

STANDARD_PILLARS = [
    ("1. Hook (25%)", "hook_score"),
    ("2. Độ bám tin Cosine (35%)", "trend_similarity_score"),
    ("3. Cấu trúc & Độ dài (20%)", "pacing_score"),
    ("4. Kêu gọi CTA (20%)", "cta_score"),
]


def is_valid_http_url(url: Any) -> bool:
    """Kiểm tra chuỗi URL có tiền tố http:// hoặc https:// hợp lệ."""
    return isinstance(url, str) and url.strip().startswith(("http://", "https://"))


def render_clean_html(raw_html: str) -> None:
    """Loại bỏ khoảng trắng đầu dòng để tránh lỗi Markdown thụt lề khi render HTML."""
    st.markdown("".join(line.strip() for line in raw_html.splitlines() if line.strip()), unsafe_allow_html=True)


def is_positive_feedback(item: str) -> bool:
    """Phân loại mục phản hồi thuộc nhóm đạt chuẩn hay cần cải thiện."""
    lower = str(item).lower()
    if any(c in lower for c in ("gợi ý:", "thiếu", "hơi dài", "hơi ngắn", "quá dài", "quá ngắn", "xa rời", "chưa có", "vượt ngưỡng")):
        return False
    return any(c in lower for c in ("hoàn hảo", "lý tưởng", "súc tích", "bám sát", "mạch lạc", "chứa từ khóa", "kêu gọi tương tác", "đặt câu hỏi", "có câu hỏi"))


def extract_post_parts(text: str, base_post: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Tách tương đối hook, body, cta từ văn bản thuần do người dùng chỉnh sửa."""
    clean = (text or "").strip()
    if not clean:
        return {"hook": "", "body": "", "cta": "", "full_post": ""}
    if base_post and str(base_post.get("full_post", "")).strip() == clean:
        return dict(base_post)

    lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]
    non_tag = [ln for ln in lines if not (ln.split() and all(tok.startswith("#") for tok in ln.split()))]
    core = "\n".join(non_tag) if non_tag else clean
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", core) if s.strip()]
    return {
        "hook": sents[0] if sents else clean[:60],
        "body": " ".join(sents[1:-1]) if len(sents) > 2 else core,
        "cta": sents[-1] if len(sents) > 1 else "",
        "full_post": clean,
        "hashtags": list(base_post.get("hashtags", [])) if base_post else [],
    }


parse_post_components = extract_post_parts


def _source_text_from_article(article: Optional[Dict[str, Any]]) -> str:
    if not isinstance(article, dict):
        return ""
    return f"{str(article.get('title', '')).strip()} {str(article.get('summary', '')).strip()}".strip()


def resolve_active_evaluation(
    content: str,
    selected_article: Optional[Dict[str, Any]],
    platform: Optional[str] = None,
    *,
    v1_post: Optional[Dict[str, Any]] = None,
    v2_post: Optional[Dict[str, Any]] = None,
    v1_eval: Optional[Dict[str, Any]] = None,
    v2_eval: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """Xác định bộ đánh giá đang hiệu lực (giữ nguyên tin gốc của bản nháp khi đổi chủ đề ở Tab 1)."""
    plat = platform or st.session_state.get("social_platform", "facebook")
    draft_article = st.session_state.get("active_draft_article") or selected_article
    source_full = _source_text_from_article(draft_article)

    v1_p = v1_post if v1_post is not None else st.session_state.get("v1_post")
    v1_e = v1_eval if v1_eval is not None else st.session_state.get("v1_eval")
    v2_p = v2_post if v2_post is not None else st.session_state.get("v2_post")
    v2_e = v2_eval if v2_eval is not None else st.session_state.get("v2_eval")
    clean = (content or "").strip()

    if v2_p and v2_e and clean == str(v2_p.get("full_post", "")).strip():
        if str(v2_p.get("platform", plat)) == plat:
            return v2_e, v1_e
        return evaluate_post({**v2_p, "platform": plat}, source_full, platform=plat), v1_e

    if v1_p and v1_e and clean == str(v1_p.get("full_post", "")).strip():
        if str(v1_p.get("platform", plat)) == plat:
            return v1_e, None
        return evaluate_post({**v1_p, "platform": plat}, source_full, platform=plat), None

    if clean:
        parsed = extract_post_parts(clean, v2_p or v1_p)
        parsed["platform"] = plat
        return evaluate_post(parsed, source_full, platform=plat), (v1_e if v2_p else None)

    empty = evaluate_post({"hook": "", "body": "", "cta": "", "full_post": "", "platform": plat}, _source_text_from_article(selected_article), platform=plat)
    empty["overall_score"] = 0.0
    empty["breakdown"] = {"hook_score": 0.0, "trend_similarity_score": 0.0, "pacing_score": 0.0, "cta_score": 0.0}
    return empty, None
