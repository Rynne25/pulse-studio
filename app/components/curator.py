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
from app.components.utils import is_positive_feedback, render_clean_html, resolve_active_evaluation
from src.ai.generator import extract_missing_source_terms, refine_post
from src.eval.scorer import evaluate_post

logger = logging.getLogger("app.curator")
EXPERIMENT_LOG_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "experiment_history.json"


def _format_record_time(raw_ts: str) -> str:
    if not raw_ts:
        return "—"
    try:
        return datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00")).strftime("%H:%M · %d/%m")
    except Exception:
        return str(raw_ts)[:16]


def load_experiment_history() -> List[Dict[str, Any]]:
    if not EXPERIMENT_LOG_PATH.exists():
        return []
    try:
        data = json.loads(EXPERIMENT_LOG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception as exc:
        logger.warning("Không đọc được file thực nghiệm: %s", exc)
        return []


def save_experiment_record(record: Dict[str, Any]) -> None:
    history = load_experiment_history()
    history.append(record)
    try:
        EXPERIMENT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        EXPERIMENT_LOG_PATH.write_text(json.dumps(history[-100:], ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning("Không ghi được file thực nghiệm: %s", exc)


def clear_experiment_history() -> None:
    try:
        if EXPERIMENT_LOG_PATH.exists():
            EXPERIMENT_LOG_PATH.unlink()
    except Exception as exc:
        logger.warning("Không xóa được file thực nghiệm: %s", exc)


def format_markdown_report(history: List[Dict[str, Any]]) -> str:
    if not history:
        return "# Báo Cáo Thực Nghiệm\n\nChưa có dữ liệu thực nghiệm."
    n = len(history)
    avg = lambda k: sum(float(r.get(k, 0)) for r in history) / n
    av1, av2, ad = avg("score_v1"), avg("score_v2"), avg("delta")
    lines = [
        "# Báo Cáo Thực Nghiệm Tối Ưu Bài Đăng AI (v1 -> v2)", "",
        f"- **Tổng số mẫu thử nghiệm:** {n}",
        f"- **Điểm trung bình v1 (Ban đầu):** {av1:.1f} / 100",
        f"- **Điểm trung bình v2 (Sau tối ưu):** {av2:.1f} / 100",
        f"- **Mức tăng trưởng trung bình (Delta):** {'+' if ad >= 0 else ''}{ad:.1f} điểm", "",
        "| # | Thời gian | Nền tảng | Chủ đề | Điểm v1 | Điểm v2 | Delta | Hạng v2 | Tiêu đề tin gốc |",
        "|---:|---|---|---|---:|---:|---:|:---:|---|",
    ]
    for i, r in enumerate(history, 1):
        d = float(r.get("delta", 0))
        lines.append(
            f"| {i} | {_format_record_time(r.get('timestamp', ''))} | {r.get('platform', 'facebook')} "
            f"| {r.get('topic', '')} | {float(r.get('score_v1', 0)):.1f} | {float(r.get('score_v2', 0)):.1f} "
            f"| {'+' if d >= 0 else ''}{d:.1f} | {r.get('grade_v2', '')} | {str(r.get('title', '')).replace('|', '-')[:55]} |"
        )
    return "\n".join(lines)


def _classify_checklist_with_scores(
    checklist: List[str], breakdown: Dict[str, Any], metrics: Dict[str, Any],
    source_full: str, clean_content: str, platform: str = "facebook",
) -> Tuple[List[str], List[str], List[str]]:
    """Phân loại checklist theo ngưỡng điểm thực tế; ép cảnh báo & gợi ý từ khóa nếu Cosine < 85đ."""
    trend_s = float(breakdown.get("trend_similarity_score", 0.0))
    cos_raw, wc = float(metrics.get("cosine_raw", 0.0)), int(metrics.get("word_count", 0))
    missing = extract_missing_source_terms(source_full, clean_content, max_terms=10) if source_full else []
    has_override = bool(source_full) and trend_s < 85.0
    flaws: List[str] = []
    passed: List[str] = []
    for item in checklist:
        low = str(item).lower()
        if has_override and (("bám sát" in low and ("bài báo" in low or "tin thời sự" in low)) or "xa rời các từ khóa cốt lõi" in low):
            continue
        (passed if is_positive_feedback(item) else flaws).append(item)

    if has_override:
        plat = (platform or "facebook").lower().strip()
        len_t = "45-70 từ (Threads)" if plat == "threads" else "90-130 từ (Facebook)"
        if missing:
            flaws.insert(0, f"Độ bám tin gốc Cosine đạt {trend_s:.1f}/100 (Cosine={cos_raw:.3f}, chưa đạt mốc 85đ): Cần chèn nguyên văn các cụm từ tin gốc ({', '.join(missing[:6])}) và giữ độ dài {len_t}.")
        else:
            flaws.insert(0, f"Độ bám tin gốc Cosine đạt {trend_s:.1f}/100 (Cosine={cos_raw:.3f}, chưa đạt mốc 85đ): Cần cô đọng bài viết về {len_t} và bám sát từ khóa gốc.")
        if plat == "threads" and wc > 75:
            flaws.append(f"Bài Threads ({wc} từ) còn hơi dày để tối ưu Cosine: Nên rút gọn về 45-70 từ tập trung vào từ khóa gốc.")
        elif plat != "threads" and wc > 135:
            flaws.append(f"Bài Facebook ({wc} từ) hơi dài làm loãng TF-IDF Cosine: Nên rút gọn về 90-130 từ tập trung vào thực thể & số liệu tin gốc.")
    return flaws, passed, missing


def render_curator_panel(content: str, selected_article: Optional[Dict[str, Any]], topic_key: str, post_data: Dict[str, Any]) -> None:
    """Render cột phải Tab 2: Radial Gauge, Radar 4 trục, 4 Pillars, nút Tối Ưu v2 & Checklist."""
    platform, style = st.session_state.get("social_platform", "facebook"), st.session_state.get("editorial_style", "trend")
    v1_post, v1_eval, v2_post, v2_eval = (st.session_state.get(k) for k in ("v1_post", "v1_eval", "v2_post", "v2_eval"))
    active_draft = st.session_state.get("active_draft_article")
    draft_art = active_draft if isinstance(active_draft, dict) else selected_article
    src_title = draft_art.get("title", "") if draft_art else ""
    src_sum = draft_art.get("summary", "") if draft_art else ""
    src_full = f"{src_title} {src_sum}".strip()

    eval_res, base_v1 = resolve_active_evaluation(content, selected_article, platform, v1_post, v1_eval, v2_post, v2_eval, active_draft)
    score, grade = float(eval_res.get("overall_score", 0.0)), str(eval_res.get("grade", "C"))
    has_txt = bool(content.strip())
    g_title = str(eval_res.get("grade_title", "CHƯA CÓ BÀI VIẾT")) if has_txt else "CHƯA CÓ BÀI VIẾT"
    g_col = str(eval_res.get("grade_color", "#94A3B8")) if has_txt else "#94A3B8"
    breakdown, metrics, checklist = eval_res.get("breakdown", {}), eval_res.get("metrics", {}), eval_res.get("actionable_checklist", [])
    is_v2 = base_v1 is not None and has_txt
    v_badge = "v2 · ĐÃ TỐI ƯU" if is_v2 else ("v1 · BẢN NHÁP" if has_txt else "CHỜ BIÊN TẬP")
    plat_lbl = "🔵 Facebook Post" if platform == "facebook" else "⚫ Threads Post"

    with st.container(border=True):
        render_clean_html(
            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;margin-bottom:0.85rem;">'
            f'<div><div class="panel-title">🎯 Ban Giám Tuyển &amp; Đo Lường Tường Minh (XAI)</div>'
            f'<div class="panel-subtitle" style="margin-bottom:0;">Chấm điểm trực quan {plat_lbl} trên 4 trụ cột toán học</div></div>'
            f'<span class="pill-badge">{v_badge}</span></div>'
        )
        if is_v2 and base_v1:
            v1_s = float(base_v1.get("overall_score", 0.0))
            delta = round(score - v1_s, 1)
            bg, bd, tc = ("#ECFDF5", "#A7F3D0", "#065F46") if delta >= 0 else ("#FEF3C7", "#FDE68A", "#92400E")
            render_clean_html(
                f'<div style="background:{bg};border:1px solid {bd};color:{tc};border-radius:10px;padding:0.55rem 0.85rem;font-size:0.82rem;font-weight:700;margin-bottom:0.8rem;display:flex;justify-content:space-between;align-items:center;">'
                f'<span>⚡ Kết quả vòng lặp phản hồi khép kín (v1 → v2)</span>'
                f'<span style="font-family:\'JetBrains Mono\',monospace;">{v1_s:.1f} → {score:.1f} ({"+" if delta >= 0 else ""}{delta:.1f}đ)</span></div>'
            )

        c_g, c_r = st.columns([4.6, 7.4], gap="small")
        with c_g:
            render_clean_html(build_radial_gauge_html(score, grade, g_title, g_col, v_badge))
        with c_r:
            render_clean_html(build_radar_svg_html(breakdown, breakdown_v1=base_v1.get("breakdown") if base_v1 else None))

        flaws, passed, missing = _classify_checklist_with_scores(checklist, breakdown, metrics, src_full, content.strip(), platform)
        if has_txt:
            st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
            if st.button("🔄 Tinh Chỉnh Lại (v2)" if is_v2 else "🚀 Tối Ưu Bài Đăng Tự Động Lên Hạng S (v2)", type="secondary" if is_v2 else "primary", key="btn_refine_post", width="stretch"):
                prev_s, cur_t = float(eval_res.get("overall_score", 0.0)), float(breakdown.get("trend_similarity_score", 0.0))
                with st.spinner("Đang chạy vòng lặp phản hồi khép kín cùng Gemini 4 Hydrogen để nâng cấp bài đăng..."):
                    try:
                        v2_res = refine_post(content.strip(), flaws or checklist, platform=platform, title=src_title, summary=src_sum, style=style, current_cosine_score=cur_t, missing_keywords=missing)
                        v2_res["_source_key"] = (draft_art.get("link") or src_title) if draft_art else ""
                        v2_ev = evaluate_post(v2_res, src_full, platform=platform)
                        new_s, new_t = float(v2_ev.get("overall_score", 0.0)), float(v2_ev.get("breakdown", {}).get("trend_similarity_score", 0.0))
                        if draft_art and not st.session_state.get("active_draft_article"):
                            st.session_state.active_draft_article = {k: draft_art.get(k, "") for k in ("title", "summary", "link", "thumbnail_url", "source")}
                        if st.session_state.get("v1_eval") is None:
                            st.session_state.v1_eval, st.session_state.v1_post = eval_res, post_data or {"full_post": content.strip(), "platform": platform}
                        if (new_s < prev_s) or (new_s == prev_s and new_t < cur_t):
                            st.toast(f"Bản AI vừa sinh ({new_s:.1f}đ, bám tin {new_t:.0f}đ) chưa vượt bản hiện tại ({prev_s:.1f}đ, bám tin {cur_t:.0f}đ) — đã tự động giữ bản tốt hơn.", icon="🛡️")
                        else:
                            st.session_state.v2_post, st.session_state.v2_eval = v2_res, v2_ev
                            st.session_state.editorial_editor_textarea = v2_res.get("full_post", "")
                            base_s = float(st.session_state.v1_eval.get("overall_score", prev_s))
                            rec = {
                                "timestamp": datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
                                "topic": topic_key, "platform": platform, "title": src_title or "Tự biên tập",
                                "score_v1": base_s, "score_v2": new_s, "delta": round(new_s - base_s, 1),
                                "grade_v1": st.session_state.v1_eval.get("grade", "B"), "grade_v2": v2_ev.get("grade", "A"),
                                "cosine_v1": float(st.session_state.v1_eval.get("metrics", {}).get("cosine_raw", 0.0)),
                                "cosine_v2": float(v2_ev.get("metrics", {}).get("cosine_raw", 0.0)),
                                "model_name": v2_res.get("model_name", "gemini"),
                            }
                            save_experiment_record(rec)
                            st.session_state.experiment_history = load_experiment_history()
                            st.toast(f"Đã tối ưu thành công: {base_s:.1f} → {new_s:.1f}đ (Hạng {rec['grade_v2']})!", icon="🚀")
                            st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi tối ưu tự động: {exc}")

        st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)
        render_clean_html(build_four_pillars_html(breakdown, breakdown_v1=base_v1.get("breakdown") if base_v1 else None))
        render_clean_html(
            f'<div class="stat-mini-grid"><div class="stat-mini"><div class="stat-mini-label">📝 Độ dài thực tế</div>'
            f'<div class="stat-mini-val">{int(metrics.get("word_count", 0))} từ</div></div>'
            f'<div class="stat-mini"><div class="stat-mini-label">📐 Cosine bám tin gốc</div>'
            f'<div class="stat-mini-val">{float(metrics.get("cosine_raw", 0.0)):.3f}</div></div></div>'
        )
        if has_txt:
            render_clean_html('<div style="font-size:0.8rem;font-weight:700;color:#334155;margin:0.85rem 0 0.4rem;">📋 Phản Hồi Khắc Phục &amp; Điểm Mạnh (XAI Checklist)</div>')
            for item in flaws:
                render_clean_html(f'<div class="check-item flaw"><span class="check-icon">!</span><span>{html.escape(item)}</span></div>')
            for item in passed:
                render_clean_html(f'<div class="check-item ok"><span class="check-icon">✓</span><span>{html.escape(item)}</span></div>')
            if v1_post and v2_post:
                with st.expander("🔍 So sánh chi tiết văn bản trước (v1) và sau tối ưu (v2)", expanded=False):
                    c1, c2 = st.columns(2, gap="small")
                    with c1:
                        st.markdown("**Bản nháp v1:**")
                        st.caption(f"Hook: {v1_post.get('hook', '')}")
                        st.caption(f"CTA: {v1_post.get('cta', '')}")
                    with c2:
                        st.markdown("**Bản tối ưu v2:**")
                        st.caption(f"Hook: {v2_post.get('hook', '')}")
                        st.caption(f"CTA: {v2_post.get('cta', '')}")


def render_experiment_lab_tab() -> None:
    """Render Tab 3: Biểu đồ SVG tăng trưởng thực nghiệm, bảng lịch sử & xuất báo cáo CSV/Markdown."""
    if "experiment_history" not in st.session_state:
        st.session_state.experiment_history = load_experiment_history()
    history = st.session_state.get("experiment_history", [])

    with st.container(border=True):
        c_head, c_clr = st.columns([9.2, 2.8], gap="small")
        with c_head:
            render_clean_html(
                '<div class="panel-title">📊 Phòng Thử Nghiệm &amp; Đối Chứng Định Lượng (v1 → v2)</div>'
                '<div class="panel-subtitle">Lưu vết mọi chu kỳ tối ưu hóa tự động bằng vòng lặp phản hồi khép kín để phục vụ báo cáo khoa học</div>'
            )
        with c_clr:
            if history and st.button("🗑️ Xóa Lịch Sử Thử Nghiệm", type="secondary", key="btn_clear_experiments", width="stretch"):
                clear_experiment_history()
                st.session_state.experiment_history = []
                st.toast("Đã xóa sạch lịch sử thực nghiệm.", icon="🗑️")
                st.rerun()

        if not history:
            st.info("Chưa có mẫu đối chứng nào được ghi nhận. Hãy vào **Tab 2**, nhấn **✨ Soạn Bài Viết Tối Ưu** (v1) sau đó nhấn **🚀 Tối Ưu Bài Đăng Tự Động Lên Hạng S (v2)** — hệ thống sẽ tự động lưu mẫu thực nghiệm vào đây.")
            return

        n = len(history)
        av1 = sum(float(r.get("score_v1", 0)) for r in history) / n
        av2 = sum(float(r.get("score_v2", 0)) for r in history) / n
        ad = sum(float(r.get("delta", 0)) for r in history) / n
        s_cnt = sum(1 for r in history if r.get("grade_v2") == "S")
        render_clean_html(
            f'<div class="kpi-grid" style="margin-bottom:0.85rem;">'
            f'<div class="kpi-card indigo"><div class="kpi-label">Tổng mẫu thử nghiệm</div><div class="kpi-main-row"><div class="kpi-value">{n}</div><div class="kpi-sub">Đạt Hạng S: {s_cnt}/{n}</div></div></div>'
            f'<div class="kpi-card slate"><div class="kpi-label">Điểm TB Trước (v1)</div><div class="kpi-main-row"><div class="kpi-value">{av1:.1f}</div><div class="kpi-sub">/ 100 điểm</div></div></div>'
            f'<div class="kpi-card emerald"><div class="kpi-label">Điểm TB Sau (v2)</div><div class="kpi-main-row"><div class="kpi-value">{av2:.1f}</div><div class="kpi-sub">/ 100 điểm</div></div></div>'
            f'<div class="kpi-card amber"><div class="kpi-label">Tăng trưởng TB (Delta)</div><div class="kpi-main-row"><div class="kpi-value">{"+" if ad >= 0 else ""}{ad:.1f}đ</div><div class="kpi-sub-green">Hiệu quả vòng lặp XAI</div></div></div></div>'
        )
        render_clean_html(build_experiment_trend_html(history))

        rows = [
            {
                "STT": i, "Thời gian": _format_record_time(r.get("timestamp", "")), "Nền tảng": str(r.get("platform", "facebook")).capitalize(),
                "Chủ đề": r.get("topic", ""), "Điểm v1": round(float(r.get("score_v1", 0)), 1), "Điểm v2": round(float(r.get("score_v2", 0)), 1),
                "Delta": f"{'+' if float(r.get('delta', 0)) >= 0 else ''}{float(r.get('delta', 0)):.1f}",
                "Hạng v2": r.get("grade_v2", ""), "Cosine v2": round(float(r.get("cosine_v2", 0)), 3), "Tiêu đề tin gốc": str(r.get("title", ""))[:70],
            }
            for i, r in enumerate(history, 1)
        ]
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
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
