"""Masthead Header, Stepper 3 bước & Hàng 4 Thẻ KPI Tổng Quan (Swiss Bento Light)."""

from datetime import datetime, timedelta, timezone
import html
from typing import Any, Dict, List, Optional
import streamlit as st

from app.components.utils import render_clean_html


def render_studio_header(has_draft: bool, has_refined: bool) -> None:
    """Render thanh đầu trang thương hiệu, đèn LIVE, thanh tiến trình 3 bước & Popover công thức."""
    now_str = datetime.now(timezone(timedelta(hours=7))).strftime("%H:%M · %d/%m/%Y")
    s1 = "done" if has_draft else "active"
    s2 = "done" if has_refined else ("active" if has_draft else "")
    s3 = "active" if has_refined else ""
    c1, c2, c3 = ("✓" if has_draft else "1"), ("✓" if has_refined else "2"), "3"

    col_brand, col_stepper, col_help = st.columns([2.2, 2.3, 0.85], gap="small")
    with col_brand:
        render_clean_html(
            '<div style="display:flex;align-items:center;gap:0.7rem;padding:0.15rem 0;">'
            '<div style="width:40px;height:40px;border-radius:11px;background:linear-gradient(135deg,#4F46E5 0%,#0EA5E9 100%);display:flex;align-items:center;justify-content:center;color:#FFFFFF;font-size:1.15rem;box-shadow:0 4px 12px rgba(79,70,229,0.28);flex-shrink:0;">⚡</div>'
            '<div style="min-width:0;">'
            '<div style="display:flex;align-items:center;gap:0.5rem;flex-wrap:wrap;">'
            '<span style="font-family:\'Space Grotesk\',sans-serif;font-size:1.3rem;font-weight:700;color:#0F172A;letter-spacing:-0.025em;line-height:1.15;">The Pulse Studio</span>'
            f'<span class="live-badge"><span class="live-dot"></span>LIVE · {now_str}</span>'
            '</div>'
            '<div style="font-size:0.78rem;color:#64748B;margin-top:2px;">Phân tích xu hướng NLP &amp; Tối ưu bài đăng mạng xã hội với Gemini 4 Hydrogen</div>'
            '</div></div>'
        )
    with col_stepper:
        render_clean_html(
            '<div style="display:flex;justify-content:center;align-items:center;height:100%;padding-top:0.2rem;">'
            '<div class="stepper-bar">'
            f'<span class="step-pill {s1}">{c1}. Radar NLP</span><span class="step-arrow">›</span>'
            f'<span class="step-pill {s2}">{c2}. Biên soạn v1</span><span class="step-arrow">›</span>'
            f'<span class="step-pill {s3}">{c3}. Tối ưu v2</span>'
            '</div></div>'
        )
    with col_help:
        with st.popover("📐 Công thức XAI", width="stretch"):
            st.markdown(
                """
                **Kiến trúc Khoa học Dữ liệu & Chấm điểm XAI**
                - **Khai phá từ khóa:** `TF-IDF N-grams (1..3)` + lọc stopwords tiếng Việt
                - **Điểm tổng hợp Viral (0–100):**
                  - `25%` **Hook mở đầu** (câu hỏi, con số, từ khóa gây tò mò)
                  - `35%` **Độ bám tin gốc** (`Cosine Similarity` TF-IDF bài viết vs bài báo)
                  - `20%` **Cấu trúc & Nhịp điệu** (độ dài tối ưu nền tảng, phân đoạn)
                  - `20%` **Kêu gọi tương tác CTA** (khơi gợi bình luận cuối bài)
                - **Mốc Hạng S:** Tổng điểm **≥ 85.0 / 100**
                """
            )
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)


def render_kpi_ribbon(
    trend_data: Dict[str, Any],
    articles: List[Dict[str, Any]],
    active_eval: Optional[Dict[str, Any]],
    v1_eval: Optional[Dict[str, Any]],
    history: List[Dict[str, Any]],
) -> None:
    """Hiển thị hàng 4 thẻ KPI tổng quan đồng bộ thời gian thực (Swiss Bento Light)."""
    top_kws = trend_data.get("keywords") or trend_data.get("top_keywords") or []
    if top_kws:
        first = top_kws[0]
        if isinstance(first, (tuple, list)) and len(first) >= 2:
            top_kw_name, top_kw_score = str(first[0]), float(first[1])
        else:
            top_kw_name, top_kw_score = str(first.get("keyword", "")), float(first.get("score", 0.0))
    else:
        top_kw_name, top_kw_score = "Đang quét...", 0.0

    sent = trend_data.get("sentiment", {})
    pos_pct = float(sent.get("positive", sent.get("positive_pct", 0.0)))
    neg_pct = float(sent.get("negative", sent.get("negative_pct", 0.0)))
    neu_pct = float(sent.get("neutral", sent.get("neutral_pct", 0.0)))
    dom_label, dom_pct, sent_accent = (
        ("Tích cực", pos_pct, "#10B981") if pos_pct >= neg_pct and pos_pct >= neu_pct
        else (("Tiêu cực", neg_pct, "#EF4444") if neg_pct >= pos_pct and neg_pct >= neu_pct else ("Trung tính", neu_pct, "#F59E0B"))
    )

    if active_eval and float(active_eval.get("overall_score", 0.0)) > 0:
        cur_score = float(active_eval["overall_score"])
        score_text = f"{cur_score:.1f}/100"
        if v1_eval:
            delta = cur_score - float(v1_eval.get("overall_score", 0.0))
            score_sub, score_accent = f"v2 tối ưu ({delta:+.1f}đ so với v1)", ("#10B981" if cur_score >= 85 else "#4F46E5")
        else:
            score_sub, score_accent = ("Đạt chuẩn Hạng S (≥85đ)" if cur_score >= 85 else "Sẵn sàng tinh chỉnh v2"), ("#10B981" if cur_score >= 85 else "#4F46E5")
    else:
        score_text, score_sub, score_accent = "—", "Chưa biên soạn ở Tab 2", "#94A3B8"

    if history:
        deltas = [float(r.get("delta", 0.0)) for r in history]
        exp_val, exp_sub = f"{sum(deltas) / len(deltas):+.1f}đ", f"TB qua {len(history)} lượt thực nghiệm"
    else:
        exp_val, exp_sub = "0 lượt", "Chưa có dữ liệu đối chứng"

    cards = [
        ("#4F46E5", "Từ khóa dẫn đầu", "TF-IDF", top_kw_name, f"Trọng số {top_kw_score:.1f} · {len(articles)} bài báo"),
        (sent_accent, "Sắc thái dư luận", "NLP", f"{dom_label} {dom_pct:.0f}%", f"+{pos_pct:.0f}% · −{neg_pct:.0f}% · ={neu_pct:.0f}%"),
        (score_accent, "Điểm Viral hiện tại", "XAI", score_text, score_sub),
        ("#6366F1", "Hiệu quả tối ưu Δ", "v1 → v2", exp_val, exp_sub),
    ]
    cards_html = "".join(
        f'<div class="kpi-card" style="--kpi-accent:{acc};">'
        f'<div class="kpi-label"><span>{lbl}</span><span class="kpi-tag">{tag}</span></div>'
        f'<div class="kpi-main-row"><div class="kpi-value" title="{html.escape(val)}">{html.escape(val)}</div>'
        f'<div class="kpi-sub">{html.escape(sub)}</div></div></div>'
        for acc, lbl, tag, val, sub in cards
    )
    render_clean_html(f'<div class="kpi-grid">{cards_html}</div>')
