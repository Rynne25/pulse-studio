"""Masthead Header, Stepper 3 bước & Hàng 4 Thẻ KPI Tổng Quan (Swiss Bento Light)."""

from datetime import datetime, timedelta, timezone
import html
from typing import Any, Dict, List, Optional
import streamlit as st

from app.components.utils import render_clean_html


def render_masthead(current_step: int = 1) -> None:
    """Render thanh đầu trang thương hiệu, tín hiệu LIVE, thanh tiến trình 3 bước & Popover công thức."""
    now_str = datetime.now(timezone(timedelta(hours=7))).strftime("%H:%M · %d/%m/%Y")
    steps = [(1, "1. Radar Xu Hướng"), (2, "2. Biên Tập AI"), (3, "3. Tối Ưu Hạng S")]
    chips = []
    for num, label in steps:
        cls = "step-chip done" if num < current_step else ("step-chip active" if num == current_step else "step-chip")
        chips.append(f'<span class="{cls}">{"✓ " if num < current_step else ""}{label}</span>')
    stepper_html = '<span class="step-arrow">›</span>'.join(chips)

    col_left, col_right = st.columns([9.4, 2.6], gap="small")
    with col_left:
        render_clean_html(f"""
        <div class="masthead-bar">
            <div class="brand-group">
                <div class="brand-logo">⚡</div>
                <div>
                    <div class="brand-title">THE PULSE STUDIO</div>
                    <div class="brand-subtitle">Phân Tích Xu Hướng Mạng Xã Hội &amp; Tối Ưu Bài Đăng AI (Facebook · Threads)</div>
                </div>
            </div>
            <div style="display:flex;align-items:center;gap:0.75rem;flex-wrap:wrap;">
                <div class="stepper-bar">{stepper_html}</div>
                <span class="live-badge"><span class="live-dot"></span>LIVE · {now_str}</span>
            </div>
        </div>""")
    with col_right:
        with st.popover("📐 Công thức chấm điểm", width="stretch"):
            st.markdown("#### Cơ chế Đo lường Tường minh (XAI)")
            st.latex(r"\text{Score} = 0.25\,H + 0.35\,S_{\text{cos}} + 0.20\,P + 0.20\,C")
            st.markdown(
                "- **H (25%) — Hook mở đầu:** Câu hỏi nghi vấn, từ khóa gây tò mò & độ súc tích ≤ 15 từ.\n"
                "- **S_cos (35%) — Độ bám tin gốc:** Độ tương đồng **Cosine Similarity** trên không gian **TF-IDF N-grams (1, 2)**.\n"
                "- **P (20%) — Cấu trúc & Nhịp điệu:** Độ dài tối ưu theo nền tảng (*Facebook 75–220 từ*, *Threads 35–85 từ*).\n"
                "- **C (20%) — Kêu gọi tương tác (CTA):** Từ khóa khuyến khích bình luận & câu hỏi mở `?`.\n\n"
                "**Xếp hạng:** `S ≥ 85` · `A ≥ 70` · `B ≥ 50` · `C < 50`."
            )


def render_kpi_ribbon(
    articles: List[Dict[str, Any]],
    trend_data: Dict[str, Any],
    active_eval: Optional[Dict[str, Any]],
    v1_eval: Optional[Dict[str, Any]],
    v2_eval: Optional[Dict[str, Any]],
    experiment_history: List[Dict[str, Any]],
) -> None:
    """Render hàng 4 thẻ KPI tổng quan đồng bộ trạng thái thời gian thực."""
    n_art = len(articles)
    top_kw = trend_data.get("keywords", [])
    top_kw_text = f"#{top_kw[0][0]}" if top_kw else "Đang phân tích"
    src_name = articles[0].get("source", "Báo chí") if articles else "RSS Feed"

    senti = trend_data.get("sentiment", {})
    pos_pct, neg_pct = float(senti.get("positive", 50.0)), float(senti.get("negative", 0.0))
    tone_label = trend_data.get("overall_tone", "Sôi động").split("/")[0].strip()

    if active_eval and active_eval.get("overall_score", 0) > 0:
        score_disp = f"{active_eval['overall_score']:.1f}"
        grade = active_eval.get("grade", "B")
        score_sub = (
            f"Hạng {grade} · +{v2_eval['overall_score'] - v1_eval['overall_score']:.1f}đ (v2)"
            if (v2_eval and v1_eval and active_eval is v2_eval)
            else f"Hạng {grade} · Bản nháp v1"
        )
        score_cls = "kpi-sub-green" if grade in ("S", "A") else "kpi-sub"
    else:
        score_disp, score_sub, score_cls = "—", "Chưa biên tập", "kpi-sub"

    n_exp = len(experiment_history)
    if n_exp > 0:
        avg_d = sum(float(r.get("delta", 0)) for r in experiment_history) / n_exp
        exp_disp, exp_sub = f"{n_exp} mẫu", f"TB {'+' if avg_d >= 0 else ''}{avg_d:.1f}đ (v1→v2)"
    else:
        exp_disp, exp_sub = "0 mẫu", "Chưa đối chứng"

    cards = [
        ("indigo", "📡 Tin Tức Quét Được", f"{n_art} bài", f"{src_name} · {top_kw_text[:22]}", "kpi-sub"),
        ("emerald", "🎭 Sắc Thái Cộng Đồng", f"{pos_pct:.0f}% Tích cực", f"{tone_label} · {neg_pct:.0f}% Tranh cãi", "kpi-sub"),
        ("amber", "🎯 Điểm Viral Hiện Tại", score_disp, score_sub, score_cls),
        ("slate", "🧪 Thực Nghiệm Đối Chứng", exp_disp, exp_sub, "kpi-sub"),
    ]
    cards_html = "".join(
        f'<div class="kpi-card {acc}"><div class="kpi-label">{lbl}</div>'
        f'<div class="kpi-main-row"><div class="kpi-value">{html.escape(val)}</div>'
        f'<div class="{scls}">{html.escape(sub)}</div></div></div>'
        for acc, lbl, val, sub, scls in cards
    )
    render_clean_html(f'<div class="kpi-grid">{cards_html}</div>')
