"""
TIỆN ÍCH DÙNG CHUNG & ĐÁNH GIÁ TRẠNG THÁI
- Kiểm tra URL HTTP/HTTPS hợp lệ
- Render HTML sạch không dính lỗi Markdown thụt lề
- Bóc tách thành phần bài viết và giải quyết đánh giá v1 / v2 đang hiệu lực
"""

import re
from typing import Dict, Any, List, Optional, Tuple
import streamlit as st

from src.eval.scorer import evaluate_post

STANDARD_PILLARS = [
    ("1. Hook (25%)", "hook_score"),
    ("2. Độ bám tin Cosine (35%)", "trend_similarity_score"),
    ("3. Cấu trúc & Độ dài (20%)", "pacing_score"),
    ("4. Kêu gọi CTA (20%)", "cta_score"),
]


def is_valid_http_url(url: str) -> bool:
    """Kiểm tra chuỗi URL có tiền tố http:// hoặc https:// hợp lệ."""
    return isinstance(url, str) and url.strip().startswith(("http://", "https://"))


def render_clean_html(raw_html: str) -> None:
    """Loại bỏ khoảng trắng đầu dòng để tránh lỗi Markdown thụt lề khi render HTML."""
    cleaned_lines = [line.strip() for line in raw_html.splitlines() if line.strip()]
    st.markdown("".join(cleaned_lines), unsafe_allow_html=True)


def is_positive_feedback(item: str) -> bool:
    """Phân loại mục phản hồi thuộc nhóm đạt chuẩn (✅) hay cần cải thiện (💡)."""
    lower = str(item).lower()
    negative_cues = (
        "gợi ý:", "thiếu", "hơi dài", "hơi ngắn",
        "quá dài", "quá ngắn", "xa rời", "chưa có", "vượt ngưỡng",
    )
    if any(cue in lower for cue in negative_cues):
        return False
    positive_cues = (
        "hoàn hảo", "lý tưởng", "súc tích", "bám sát", "mạch lạc",
        "chứa từ khóa", "kêu gọi tương tác", "đặt câu hỏi", "có câu hỏi",
    )
    return any(cue in lower for cue in positive_cues)


def extract_post_parts(text: str) -> Dict[str, str]:
    """Tách tương đối hook, body, cta từ văn bản thuần do người dùng chỉnh sửa."""
    clean = (text or "").strip()
    if not clean:
        return {"hook": "", "body": "", "cta": "", "full_post": ""}

    lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]
    non_tag_lines: List[str] = []
    for ln in lines:
        tokens = ln.split()
        if tokens and all(tok.startswith("#") for tok in tokens):
            continue
        non_tag_lines.append(ln)

    core_text = "\n".join(non_tag_lines) if non_tag_lines else clean
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", core_text) if s.strip()]

    hook = sentences[0] if sentences else clean[:60]
    cta = sentences[-1] if len(sentences) > 1 else ""
    body = " ".join(sentences[1:-1]) if len(sentences) > 2 else core_text
    return {
        "hook": hook,
        "body": body,
        "cta": cta,
        "full_post": clean,
    }


def resolve_active_evaluation(
    content: str,
    selected_article: Optional[Dict[str, Any]],
) -> Tuple[Dict[str, Any], Optional[float]]:
    """Xác định bộ đánh giá đang hiệu lực (v2, v1, hoặc bài viết đang sửa tay/đổi bài nguồn)."""
    platform = st.session_state.get("social_platform", "facebook")
    source_title = selected_article.get("title", "") if selected_article else ""
    source_summary = selected_article.get("summary", "") if selected_article else ""
    source_full = f"{source_title} {source_summary}".strip()
    cur_source_key = (selected_article.get("link") or source_title) if selected_article else ""

    v1_post = st.session_state.get("v1_post")
    v1_eval = st.session_state.get("v1_eval")
    v2_post = st.session_state.get("v2_post")
    v2_eval = st.session_state.get("v2_eval")

    clean_content = (content or "").strip()

    if v2_post and v2_eval and clean_content == str(v2_post.get("full_post", "")).strip():
        same_source = str(v2_post.get("_source_key", cur_source_key)) == cur_source_key
        same_plat = str(v2_post.get("platform", platform)) == platform
        if same_source and same_plat:
            delta = (
                round(float(v2_eval.get("overall_score", 0.0)) - float(v1_eval.get("overall_score", 0.0)), 1)
                if v1_eval
                else None
            )
            return v2_eval, delta
        live_v2 = evaluate_post({**v2_post, "platform": platform}, source_full, platform=platform)
        delta = (
            round(float(live_v2.get("overall_score", 0.0)) - float(v1_eval.get("overall_score", 0.0)), 1)
            if (v1_eval and same_source and same_plat)
            else None
        )
        return live_v2, delta

    if v1_post and v1_eval and clean_content == str(v1_post.get("full_post", "")).strip():
        same_source = str(v1_post.get("_source_key", cur_source_key)) == cur_source_key
        same_plat = str(v1_post.get("platform", platform)) == platform
        if same_source and same_plat:
            return v1_eval, None
        return evaluate_post({**v1_post, "platform": platform}, source_full, platform=platform), None

    if clean_content:
        parsed_parts = extract_post_parts(clean_content)
        parsed_parts["platform"] = platform
        return evaluate_post(parsed_parts, source_full, platform=platform), None

    empty_eval = evaluate_post(
        {"hook": "", "body": "", "cta": "", "full_post": "", "platform": platform},
        source_full,
        platform=platform,
    )
    empty_eval["overall_score"] = 0.0
    empty_eval["breakdown"] = {
        "hook_score": 0.0,
        "trend_similarity_score": 0.0,
        "pacing_score": 0.0,
        "cta_score": 0.0,
    }
    return empty_eval, None
