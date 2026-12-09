"""Tiện ích dùng chung: kiểm tra URL, render HTML sạch, bóc tách bài viết và đồng bộ đánh giá v1/v2."""

import re
from typing import Any, Dict, List, Optional, Tuple
import streamlit as st

from src.eval.scorer import evaluate_post

_RE_LINE_START = re.compile(r"(?m)^[ \t]+")


def is_valid_http_url(url: Any) -> bool:
    """Kiểm tra chuỗi là đường dẫn HTTP/HTTPS hợp lệ."""
    return isinstance(url, str) and url.strip().startswith(("http://", "https://"))


def render_clean_html(raw_html: str) -> None:
    """Render HTML sạch không bị Markdown hiểu nhầm khối thụt lề 4 spaces là code block."""
    st.markdown(_RE_LINE_START.sub("", raw_html).strip(), unsafe_allow_html=True)


def is_positive_feedback(text: str) -> bool:
    """Phân loại phản hồi XAI tích cực (đạt chuẩn) hay cảnh báo cần khắc phục."""
    t = str(text or "").strip().lower()
    if t.startswith(("gợi ý:", "thiếu", "hơi ", "quá ", "vượt", "bài viết thiếu", "bài viết hơi", "chưa có")):
        return False
    return any(
        k in t
        for k in (
            "có câu hỏi", "chứa từ khóa", "súc tích", "bám sát", "lý tưởng",
            "hoàn hảo", "mạch lạc", "rõ ràng", "câu hỏi mở",
        )
    )


def parse_post_components(content: str, post_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Bóc tách hook, body, cta từ văn bản hiện tại (ưu tiên cấu trúc gốc khi nội dung chưa đổi)."""
    raw = str(content or "").strip()
    if post_data and str(post_data.get("full_post", "")).strip() == raw and post_data.get("hook"):
        return {
            "hook": post_data.get("hook", ""),
            "body": post_data.get("body", ""),
            "cta": post_data.get("cta", ""),
            "full_post": raw,
        }
    lines = [ln.strip() for ln in raw.split("\n") if ln.strip()]
    if not lines:
        return {"hook": "", "body": "", "cta": "", "full_post": ""}
    non_hash = [ln for ln in lines if not ln.startswith("#")] or lines
    hook = non_hash[0]
    cta = non_hash[-1] if len(non_hash) >= 2 else ""
    body = "\n\n".join(non_hash[1:-1]) if len(non_hash) >= 3 else (non_hash[1] if len(non_hash) == 2 else raw)
    return {"hook": hook, "body": body, "cta": cta, "full_post": raw}


def resolve_active_evaluation(
    content: str,
    selected_article: Optional[Dict[str, Any]],
    platform: str,
    v1_post: Optional[Dict[str, Any]],
    v1_eval: Optional[Dict[str, Any]],
    v2_post: Optional[Dict[str, Any]],
    v2_eval: Optional[Dict[str, Any]],
    active_draft_article: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """Trả về (đánh giá hiện tại, đánh giá gốc v1 để so sánh delta) ổn định theo nguồn tin bản nháp."""
    clean = str(content or "").strip()
    source_art = active_draft_article if isinstance(active_draft_article, dict) else selected_article
    source_full = f"{source_art.get('title', '')} {source_art.get('summary', '')}".strip() if source_art else ""
    art_key = (source_art.get("link") or source_art.get("title", "")) if source_art else ""

    if clean:
        if v2_post and v2_eval and str(v2_post.get("full_post", "")).strip() == clean:
            if (v2_post.get("platform") or platform) == platform and (not v2_post.get("_source_key") or v2_post.get("_source_key") == art_key):
                return v2_eval, v1_eval
        if v1_post and v1_eval and str(v1_post.get("full_post", "")).strip() == clean:
            if (v1_post.get("platform") or platform) == platform and (not v1_post.get("_source_key") or v1_post.get("_source_key") == art_key):
                return v1_eval, None

        base = v2_post if (v2_post and str(v2_post.get("full_post", "")).strip() == clean) else v1_post
        eval_res = evaluate_post(parse_post_components(clean, base), source_full, platform=platform)
        return eval_res, (v1_eval if v2_post else None)

    empty = evaluate_post({"hook": "", "body": "", "cta": "", "full_post": ""}, source_full, platform=platform)
    empty["overall_score"] = 0.0
    empty["breakdown"] = {"hook_score": 0.0, "trend_similarity_score": 0.0, "pacing_score": 0.0, "cta_score": 0.0}
    return empty, None
