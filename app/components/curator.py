"""Ban Giám Tuyển (Curator), Tối Ưu Khép Kín v1 -> v2 & Phòng Thử Nghiệm Đối Chứng (Zero Pandas / Zero Altair)."""

import csv
from datetime import datetime, timedelta, timezone
import html
import io
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import streamlit as st

from app.components.charts import build_experiment_trend_html, build_four_pillars_html, build_radar_svg_html, build_radial_gauge_html
from app.components.utils import is_positive_feedback, parse_post_components, render_clean_html, resolve_active_evaluation
from src.ai.generator import extract_missing_source_terms, refine_post
from src.eval.scorer import evaluate_post

logger = logging.getLogger(__name__)
EXPERIMENT_HISTORY_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "experiment_history.json"
EXPERIMENT_LOG_PATH = EXPERIMENT_HISTORY_PATH


def load_experiment_history() -> List[Dict[str, Any]]:
    if not EXPERIMENT_HISTORY_PATH.exists():
        return []
    try:
        data = json.loads(EXPERIMENT_HISTORY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_experiment_record(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    history = load_experiment_history()
    history.append(record)
    EXPERIMENT_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    EXPERIMENT_HISTORY_PATH.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    return history


def clear_experiment_history() -> None:
    EXPERIMENT_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    EXPERIMENT_HISTORY_PATH.write_text("[]", encoding="utf-8")


def _get_grade_info(score: float) -> Tuple[str, str, str]:
    if score >= 85.0:
        return "S", "SIÊU TIỀM NĂNG VIRAL", "#10B981"
    if score >= 70.0:
        return "A", "CHẤT LƯỢNG CAO", "#4F46E5"
    if score >= 55.0:
        return "B", "ĐẠT YÊU CẦU", "#F59E0B"
    return "C", "CẦN TỐI ƯU SÂU", "#EF4444"


def _classify_checklist_with_scores(
    feedback_list: List[str],
    breakdown: Dict[str, Any],
    metrics: Dict[str, Any],
    source_text: str = "",
    content: str = "",
    platform: str = "facebook",
    style: str = "trend",
) -> Tuple[List[str], List[str], List[str]]:
    """Tách khuyến nghị thành (flaws, passed, missing_source_terms); ép gắn cờ khi Cosine < 85."""
    trend_score = float(breakdown.get("trend_similarity_score", 0.0))
    cos_raw = float(metrics.get("cosine_raw", 0.0))
    missing_terms = extract_missing_source_terms(source_text, content, max_terms=6) if source_text else []

    flaws: List[str] = []
    passed: List[str] = []
    for item in feedback_list:
        txt = str(item)
        low = txt.lower()
        is_cos_item = any(k in low for k in ("bám sát", "xa rời", "cosine", "từ khóa cốt lõi"))
        if is_cos_item and trend_score < 85.0:
            continue
        if is_positive_feedback(txt):
            passed.append(txt)
        else:
            flaws.append(txt)

    if trend_score < 85.0:
        if platform == "threads":
            rng = "60-85 từ (Threads Phân tích chuyên sâu)" if style == "deep" else "45-70 từ (Threads)"
        else:
            rng = (
                "160-220 từ (Facebook Phân tích chuyên sâu — giữ đủ chiều sâu lập luận, không cắt ngắn)"
                if style == "deep"
                else "90-130 từ (Facebook)"
            )
        hint = f" (bổ sung: {', '.join(missing_terms[:4])})" if missing_terms else ""
        flaws.insert(
            0,
            f"Độ bám tin gốc Cosine đạt {trend_score:.1f}/100 (raw={cos_raw:.3f}, chuẩn ≥85). "
            f"Giữ đúng cụm từ khóa tin gốc{hint} trong độ dài {rng}.",
        )
    return flaws, passed, missing_terms


def format_markdown_report(history: List[Dict[str, Any]]) -> str:
    """Xuất bảng đối chứng thực nghiệm v1 -> v2 định dạng Markdown."""
    if not history:
        return "# Báo Cáo Thực Nghiệm\n\nChưa có dữ liệu lượt chạy.\n"
    n = len(history)
    avg_v1 = sum(float(r.get("score_v1", r.get("v1_score", 0.0))) for r in history) / n
    avg_v2 = sum(float(r.get("score_v2", r.get("v2_score", 0.0))) for r in history) / n
    avg_d = sum(float(r.get("delta", 0.0)) for r in history) / n
    s_cnt = sum(1 for r in history if float(r.get("score_v2", r.get("v2_score", 0.0))) >= 85.0)
    lines = [
        "# BÁO CÁO THỰC NGHIỆM ĐỐI CHỨNG VÒNG LẶP PHẢN HỒI KHÉP KÍN (v1 → v2)", "",
        f"- **Tổng số lượt thực nghiệm:** {n}",
        f"- **Điểm trung bình v1:** {avg_v1:.1f} / 100",
        f"- **Điểm trung bình v2:** {avg_v2:.1f} / 100",
        f"- **Mức cải thiện trung bình (Δ):** {avg_d:+.1f} điểm",
        f"- **Tỷ lệ đạt chuẩn Hạng S (≥85đ):** {s_cnt}/{n} ({s_cnt / n * 100:.0f}%)", "",
        "| STT | Thời gian | Nền tảng | Chủ đề | Điểm v1 | Điểm v2 | Δ Cải thiện | Hạng v2 |",
        "|---:|---|---|---|---:|---:|---:|:---:|",
    ]
    for i, r in enumerate(history, start=1):
        v1s = float(r.get("score_v1", r.get("v1_score", 0.0)))
        v2s = float(r.get("score_v2", r.get("v2_score", 0.0)))
        d = float(r.get("delta", 0.0))
        grade, _, _ = _get_grade_info(v2s)
        lines.append(f"| {i} | {r.get('timestamp', '')} | {r.get('platform', '')} | {r.get('topic', '')} | {v1s:.1f} | {v2s:.1f} | {d:+.1f} | {grade} |")
    return "\n".join(lines) + "\n"


def render_curator_panel(content: str, selected_article: Optional[Dict[str, Any]], topic_key: str, post_data: Optional[Dict[str, Any]]) -> None:
    """Cột phải Tab 2: Gauge + Radar + Nút tối ưu v2 (anti-regression) + 4 Trụ cột + Telemetry + XAI."""
    with st.container(border=True):
        platform = st.session_state.get("social_platform", "facebook")
        style = st.session_state.get("social_style", "trend")
        v1_post, v2_post = st.session_state.get("v1_post"), st.session_state.get("v2_post")
        v1_eval_state, v2_eval_state = st.session_state.get("v1_eval"), st.session_state.get("v2_eval")

        ver_badge = "v2 · ĐÃ TỐI ƯU" if v2_post is not None else ("v1 · BẢN NHÁP" if content.strip() else "CHỜ BÀI VIẾT")
        plat_lbl = "📘 Facebook Post" if platform == "facebook" else "🧵 Threads Post"
        style_lbl = {"trend": "🔥 Bắt trend & viral", "deep": "💡 Phân tích chuyên sâu", "brief": "⚡ Tin vắn cô đọng"}.get(style, "🔥 Bắt trend & viral")
        render_clean_html(
            '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">'
            f'<div><div class="panel-title">🎯 Ban Giám Tuyển &amp; Đo Lường Tường Minh (XAI)</div>'
            f'<div class="panel-subtitle">Chấm điểm {plat_lbl} · Phong cách: <strong>{style_lbl}</strong></div></div>'
            f'<span style="background:#EEF2FF;color:#4338CA;border:1px solid #C7D2FE;font-size:0.7rem;font-weight:700;padding:4px 10px;border-radius:999px;white-space:nowrap;">{html.escape(ver_badge)}</span></div>'
        )

        active_eval, prev_v1_eval = resolve_active_evaluation(content, selected_article, platform, v1_post=v1_post, v2_post=v2_post, v1_eval=v1_eval_state, v2_eval=v2_eval_state)
        score = float(active_eval.get("overall_score", 0.0))
        breakdown = active_eval.get("breakdown", {})
        metrics = active_eval.get("metrics", {})
        checklist = active_eval.get("actionable_checklist", [])
        v1_break = prev_v1_eval.get("breakdown") if prev_v1_eval else None
        grade, grade_title, grade_color = _get_grade_info(score) if content.strip() else ("—", "CHỜ DỮ LIỆU", "#94A3B8")

        c_gauge, c_radar = st.columns([0.88, 1.25], gap="small")
        with c_gauge:
            render_clean_html(build_radial_gauge_html(score, grade, grade_title, grade_color, ver_badge))
        with c_radar:
            render_clean_html(build_radar_svg_html(breakdown, breakdown_v1=v1_break))

        src_for_cls = st.session_state.get("active_draft_article") or selected_article or {}
        src_full_cls = f"{src_for_cls.get('title', '')} {src_for_cls.get('summary', '')}".strip() if isinstance(src_for_cls, dict) else ""
        flaws, passed, missing_for_ui = _classify_checklist_with_scores(
            checklist, breakdown, metrics, src_full_cls, content, platform=platform, style=style
        )

        if content.strip() and selected_article:
            st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
            btn_lbl = "🔁 Tinh Chỉnh Lại (v2)" if v2_post else "🚀 Tối Ưu Hóa Lên Hạng S (v2)"
            btn_type = "secondary" if v2_post else "primary"
            if st.button(btn_lbl, type=btn_type, key="btn_refine_v2", width="stretch"):
                with st.spinner("Đang chạy vòng lặp phản hồi khép kín cùng Gemini 4 Hydrogen để nâng cấp bài đăng..."):
                    try:
                        clean_content = content.strip()
                        base_dict = parse_post_components(clean_content, post_data)
                        src_art = st.session_state.get("active_draft_article") or selected_article
                        src_title, src_summary = str(src_art.get("title", "")), str(src_art.get("summary", ""))
                        src_full = f"{src_title} {src_summary}".strip()
                        baseline_eval = evaluate_post(base_dict, src_full, platform=platform)
                        cur_cos = float(baseline_eval.get("breakdown", {}).get("trend_similarity_score", 0.0))
                        missing_terms = extract_missing_source_terms(src_full, clean_content, max_terms=6)
                        flaws_for_ai = list(flaws)
                        if cur_cos < 85.0 and not any("cosine" in f.lower() for f in flaws_for_ai):
                            deep_note = (
                                " Lồng ghép từ khóa tin gốc vào từng đoạn phân tích (giữ đủ 160-220 từ trên Facebook / 60-85 từ trên Threads, KHÔNG cắt ngắn)."
                                if style == "deep"
                                else " Hãy giữ sát cụm từ chuyên môn từ tin gốc."
                            )
                            flaws_for_ai.insert(0, f"Độ bám tin gốc (Cosine) đang đạt {cur_cos:.1f}/100 (< 85).{deep_note}")
                        if not flaws_for_ai:
                            flaws_for_ai = ["Nâng cao Hook, tăng độ bám tin gốc Cosine lên >=85/100 và hoàn thiện CTA."]

                        refined = refine_post(
                            original_post=clean_content,
                            feedback_checklist=flaws_for_ai,
                            platform=platform,
                            title=src_title,
                            summary=src_summary,
                            style=style,
                            current_cosine_score=cur_cos,
                            missing_keywords=missing_terms,
                        )
                        refined_eval = evaluate_post(refined, src_full, platform=platform)
                        v1_ref = v1_eval_state or baseline_eval
                        best_prev_post = v2_post if (v2_post and v2_eval_state) else base_dict
                        best_prev_eval = v2_eval_state if (v2_post and v2_eval_state) else baseline_eval
                        prev_score = float(best_prev_eval.get("overall_score", 0.0))
                        new_score = float(refined_eval.get("overall_score", 0.0))
                        prev_cos = float(best_prev_eval.get("breakdown", {}).get("trend_similarity_score", 0.0))
                        new_cos = float(refined_eval.get("breakdown", {}).get("trend_similarity_score", 0.0))

                        if (new_score < prev_score) or (new_score == prev_score and new_cos < prev_cos):
                            st.session_state.update({
                                "v1_post": v1_post or base_dict, "v1_eval": v1_ref,
                                "v2_post": best_prev_post, "v2_eval": best_prev_eval,
                                "_pending_editor_text": str(best_prev_post.get("full_post", clean_content)),
                            })
                            st.toast(f"Giữ nguyên bản điểm cao hơn ({prev_score:.1f} vs {new_score:.1f}) để chống tụt điểm.", icon="🛡️")
                        else:
                            v1_score = float(v1_ref.get("overall_score", 0.0))
                            delta = round(new_score - v1_score, 1)
                            st.session_state.update({
                                "v1_post": v1_post or base_dict, "v1_eval": v1_ref,
                                "v2_post": refined, "v2_eval": refined_eval,
                                "_pending_editor_text": str(refined.get("full_post", "")),
                            })
                            now_vn = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d %H:%M:%S")
                            save_experiment_record({
                                "timestamp": now_vn, "platform": platform, "topic": topic_key,
                                "article_title": src_title[:120],
                                "score_v1": round(v1_score, 1), "score_v2": round(new_score, 1), "delta": delta,
                            })
                            st.toast(f"Đã tối ưu v2: {v1_score:.1f} → {new_score:.1f} ({delta:+.1f}đ)!", icon="🚀")
                        st.rerun()
                    except Exception as exc:
                        logger.error("Lỗi tối ưu v2: %s", exc)
                        st.error(f"Không thể tối ưu v2 lúc này: {exc}")

        if not content.strip():
            st.info("Bấm nút **✨ Biên Soạn Bài Đăng AI (v1)** ở cột trái để kích hoạt phân tích 4 trụ cột XAI.")
            return

        st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
        render_clean_html(build_four_pillars_html(breakdown, breakdown_v1=v1_break))

        hooks_str = ", ".join(metrics.get("hook_keywords", [])[:3]) or "Chưa có"
        ctas_str = ", ".join(metrics.get("cta_keywords", [])[:3]) or "Chưa có"
        render_clean_html(
            '<div class="telemetry-grid">'
            f'<div class="telemetry-tile"><div class="telemetry-k">📝 Độ dài thực tế</div><div class="telemetry-v">{int(metrics.get("word_count", 0))} từ</div></div>'
            f'<div class="telemetry-tile"><div class="telemetry-k">📐 Cosine bám tin gốc</div><div class="telemetry-v">{float(metrics.get("cosine_raw", 0.0)):.3f}</div></div>'
            f'<div class="telemetry-tile"><div class="telemetry-k">⚡ Từ khóa Hook</div><div class="telemetry-v" title="{html.escape(hooks_str)}">{html.escape(hooks_str)}</div></div>'
            f'<div class="telemetry-tile"><div class="telemetry-k">💬 Từ khóa CTA</div><div class="telemetry-v" title="{html.escape(ctas_str)}">{html.escape(ctas_str)}</div></div></div>'
        )

        render_clean_html('<div style="margin-top:0.78rem;margin-bottom:0.35rem;"><div class="panel-title" style="font-size:0.94rem;">⚡ Phản Hồi XAI &amp; Khuyến Nghị</div></div>')
        if score >= 85.0 and not flaws:
            render_clean_html('<div class="grade-s-celebration">🏆 Tuyệt vời! Bài đăng đạt chuẩn <strong>Hạng S</strong> toàn diện — sẵn sàng xuất bản!</div>')
        for f_txt in flaws:
            render_clean_html(f'<div class="checklist-pill" style="background:#FFFBEB;border:1px solid #FDE68A;color:#92400E;">💡 {html.escape(str(f_txt))}</div>')
        if passed:
            chips = "".join(f'<span class="passed-chip">✓ {html.escape(p)}</span>' for p in passed)
            render_clean_html(f'<div class="passed-section-title">Tiêu chí đã đạt chuẩn ({len(passed)})</div><div class="passed-chips-wrap">{chips}</div>')

        if prev_v1_eval and v2_post:
            s1, s2 = float(prev_v1_eval.get("overall_score", 0.0)), score
            d_tot = s2 - s1
            pill_cls = "delta-pill-pos" if d_tot > 0 else "delta-pill-neutral"
            render_clean_html(
                '<div style="margin-top:0.65rem;padding-top:0.55rem;border-top:1px solid #E2E8F0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">'
                f'<strong style="font-size:0.84rem;color:#0F172A;">📊 Đối Chiếu v1 → v2</strong>'
                f'<span class="{pill_cls}">{s1:.1f} → {s2:.1f} ({d_tot:+.1f} điểm)</span></div>'
            )


def render_experiment_lab_tab() -> None:
    """TAB 3: Nhật ký thực nghiệm, SVG trend v1 vs v2, bảng số liệu & xuất CSV/Markdown."""
    history = load_experiment_history()
    with st.container(border=True):
        c_head, c_clr = st.columns([3.0, 0.8], gap="small")
        with c_head:
            render_clean_html(
                '<div class="panel-title">🧪 Phòng Thử Nghiệm &amp; Nhật Ký Thực Nghiệm</div>'
                '<div class="panel-subtitle">Lưu vết định lượng mức cải thiện Δ Score qua từng lượt chạy để tổng hợp báo cáo thực nghiệm</div>'
            )
        with c_clr:
            if history and st.button("🗑️ Xóa nhật ký", key="btn_clear_history", width="stretch"):
                clear_experiment_history()
                st.toast("Đã làm sạch nhật ký thực nghiệm!", icon="🗑️")
                st.rerun()

        if not history:
            st.info("Chưa có lượt chạy tối ưu v1 → v2 nào được ghi nhận. Hãy sang Tab 2 biên soạn v1 và bấm tối ưu v2.")
            return

        n = len(history)
        avg_v1 = sum(float(r.get("score_v1", r.get("v1_score", 0.0))) for r in history) / n
        avg_v2 = sum(float(r.get("score_v2", r.get("v2_score", 0.0))) for r in history) / n
        avg_d = sum(float(r.get("delta", 0.0)) for r in history) / n
        render_clean_html(
            '<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.65rem;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:0.55rem 0.9rem;margin-top:0.25rem;">'
            f'<span style="font-size:0.82rem;color:#334155;">Tổng cộng <strong>{n}</strong> lượt chạy tối ưu v1 → v2</span>'
            '<div style="display:flex;align-items:center;gap:0.85rem;flex-wrap:wrap;font-family:\'JetBrains Mono\',monospace;font-size:0.82rem;">'
            f'<span>TB v1: <strong>{avg_v1:.1f}đ</strong></span>'
            f'<span style="color:#059669;">TB v2: <strong>{avg_v2:.1f}đ</strong></span>'
            f'<span class="delta-pill-pos">Δ {avg_d:+.1f}đ</span></div></div>'
        )

    with st.container(border=True):
        render_clean_html(
            '<div class="panel-title">📈 Biểu Đồ Cải Thiện Điểm Số (v1 → v2)</div>'
            '<div class="panel-subtitle">Đường nét đứt màu xanh thể hiện ngưỡng chuẩn Hạng S (85 điểm)</div>'
        )
        render_clean_html(build_experiment_trend_html(history))

    with st.container(border=True):
        render_clean_html(
            '<div class="panel-title">📋 Bảng Số Liệu Đối Chứng &amp; Xuất File Báo Cáo</div>'
            '<div class="panel-subtitle">Tải trực tiếp file CSV (Excel) hoặc Markdown để tổng hợp vào báo cáo đồ án</div>'
        )
        rows = [
            {
                "Lượt": i, "Thời gian": r.get("timestamp", ""), "Nền tảng": str(r.get("platform", "")).capitalize(),
                "Chủ đề": r.get("topic", ""), "Tin nguồn": r.get("article_title", ""),
                "Điểm v1": round(float(r.get("score_v1", r.get("v1_score", 0.0))), 1),
                "Điểm v2": round(float(r.get("score_v2", r.get("v2_score", 0.0))), 1),
                "Δ Cải thiện": f"{float(r.get('delta', 0.0)):+.1f}",
                "Hạng v2": _get_grade_info(float(r.get("score_v2", r.get("v2_score", 0.0))))[0],
            }
            for i, r in enumerate(history, start=1)
        ]
        st.dataframe(rows, width="stretch", hide_index=True)

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        c_csv, c_md = st.columns(2, gap="small")
        with c_csv:
            st.download_button("📥 Tải Bảng Thực Nghiệm (.CSV)", data=buf.getvalue().encode("utf-8-sig"), file_name="experiment_results.csv", mime="text/csv", key="btn_download_csv", width="stretch")
        with c_md:
            st.download_button("📥 Tải Báo Cáo Thực Nghiệm (.MD)", data=format_markdown_report(history).encode("utf-8"), file_name="experiment_report.md", mime="text/markdown", key="btn_download_md", width="stretch")
