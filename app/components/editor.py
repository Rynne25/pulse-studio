"""Tab 1 (Radar Xu Hướng & NLP) & Cột trái Tab 2 (Xưởng Biên Tập AI + Live Social Preview)."""

from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
import html
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
import streamlit as st
import streamlit.components.v1 as components

from app.components.charts import build_keywords_bi_html, build_sentiment_bi_html
from app.components.utils import is_valid_http_url, render_clean_html
from src.ai.generator import generate_social_post
from src.eval.scorer import evaluate_post
from src.nlp.trends import extract_trending_topics
from src.rss.scraper import clear_rss_cache, fetch_trending_news

logger = logging.getLogger("app.editor")

TOPICS = {
    "CongNghe": "💻 Công nghệ & Số hóa (GenK)",
    "GiaiTri": "🎬 Giải trí & Showbiz (Kenh14)",
    "KinhDoanh": "💼 Kinh doanh & Tài chính (VnExpress)",
    "DoiSong": "🌿 Đời sống & Xã hội (Tuổi Trẻ)",
}
PLATFORM_LABELS = {"facebook": "🔵 Facebook Post", "threads": "⚫ Threads Post"}
STYLE_LABELS = {"trend": "🔥 Bắt Trend sôi động", "deep": "🧠 Phân tích chuyên sâu", "brief": "⚡ Tin vắn cô đọng"}


def _format_vn_time(raw_time: str) -> str:
    """Chuyển đổi chuỗi RFC-2822 từ RSS sang giờ Việt Nam (HH:MM · DD/MM)."""
    if not raw_time:
        return "Vừa cập nhật"
    try:
        dt = parsedate_to_datetime(raw_time)
        dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
        return dt.astimezone(timezone(timedelta(hours=7))).strftime("%H:%M · %d/%m")
    except Exception:
        m = re.search(r"(\d{1,2}\s+\w+\s+\d{4}\s+\d{2}:\d{2})", str(raw_time))
        return m.group(1) if m else str(raw_time)[:16]


def init_studio_state() -> None:
    """Khởi tạo các khóa session_state cốt lõi."""
    defaults: Dict[str, Any] = {
        "editorial_topic": "CongNghe", "cached_articles": {}, "trend_cache": {}, "selected_article_idx": 0,
        "social_platform": "facebook", "editorial_style": "trend", "v1_post": None, "v1_eval": None,
        "v2_post": None, "v2_eval": None, "active_draft_article": None, "editorial_editor_textarea": "", "preview_device": "desktop",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def get_current_trend_context() -> Tuple[str, List[Dict[str, Any]], Dict[str, Any], Optional[Dict[str, Any]]]:
    """Tải và đồng bộ danh sách bài báo RSS + kết quả phân tích NLP TF-IDF cho chuyên mục hiện hành."""
    init_studio_state()
    topic_key = st.session_state.editorial_topic
    if topic_key not in TOPICS:
        topic_key = st.session_state.editorial_topic = "CongNghe"

    articles = st.session_state.cached_articles.get(topic_key)
    if not articles:
        try:
            articles = fetch_trending_news(topic=topic_key, limit=12)
        except Exception as exc:
            logger.warning("Lỗi cào tin %s: %s", topic_key, exc)
            articles = []
        st.session_state.cached_articles[topic_key] = articles
        st.session_state.trend_cache[topic_key] = extract_trending_topics(articles, top_n=8)
    elif topic_key not in st.session_state.trend_cache:
        st.session_state.trend_cache[topic_key] = extract_trending_topics(articles, top_n=8)

    idx = max(0, min(st.session_state.selected_article_idx, len(articles) - 1)) if articles else 0
    st.session_state.selected_article_idx = idx
    return topic_key, articles, st.session_state.trend_cache[topic_key], (articles[idx] if articles else None)


def render_trend_radar_tab(topic_key: str, articles: List[Dict[str, Any]], trend_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Render Tab 1: Radar Tin Tức Xu Hướng & Phân Tích NLP."""
    with st.container(border=True):
        col_head, col_ref = st.columns([9.5, 2.5], gap="small")
        with col_head:
            render_clean_html(
                '<div class="panel-title">📡 Radar Xu Hướng Báo Chí &amp; Mạng Xã Hội</div>'
                '<div class="panel-subtitle">Theo dõi dòng tin tức thời gian thực và khai phá cụm chủ đề nóng bằng TF-IDF N-grams</div>'
            )
        with col_ref:
            if st.button("🔄 Làm Mới Tin RSS", type="secondary", key="btn_refresh_rss", width="stretch"):
                clear_rss_cache()
                st.session_state.cached_articles[topic_key] = []
                st.toast("Đang tải lại dữ liệu mới nhất từ tòa soạn...", icon="🔄")
                st.rerun()

        keys = list(TOPICS.keys())
        chosen = st.selectbox(
            "Chuyên mục RSS báo chí", options=keys, index=keys.index(topic_key),
            format_func=lambda k: TOPICS[k], key="topic_selector_tab1", label_visibility="collapsed",
        )
        if chosen != topic_key:
            st.session_state.editorial_topic, st.session_state.selected_article_idx = chosen, 0
            st.rerun()

    if not articles:
        st.warning("Chưa tải được bài báo từ RSS. Vui lòng kiểm tra kết nối mạng hoặc nhấn Làm Mới Tin RSS.")
        return None

    col_kw, col_senti = st.columns([6.3, 5.7], gap="large")
    with col_kw:
        with st.container(border=True):
            render_clean_html('<div class="panel-title">🔥 Top Từ Khóa Xu Hướng (TF-IDF N-grams)</div><div class="panel-subtitle">Trọng số xuất hiện trung bình trích xuất từ các bài báo nóng nhất</div>')
            keywords = trend_data.get("keywords", [])
            if keywords:
                components.html(build_keywords_bi_html(keywords), height=max(248, len(keywords[:8]) * 36 + 26), scrolling=False)
            else:
                st.info("Chưa đủ cụm từ khóa nổi bật để vẽ biểu đồ.")

    with col_senti:
        with st.container(border=True):
            tone_badge = html.escape(trend_data.get("overall_tone", "Sôi động"))
            render_clean_html(f'<div class="panel-title">🎭 Phân Tích Sắc Thái Cộng Đồng</div><div class="panel-subtitle">Tông chủ đạo: <strong style="color:#0F172A;">{tone_badge}</strong></div>')
            components.html(build_sentiment_bi_html(trend_data.get("sentiment", {})), height=275, scrolling=False)

    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
    col_list, col_detail = st.columns([6.3, 5.7], gap="large")
    with col_list:
        with st.container(border=True):
            render_clean_html(f'<div class="panel-title">📰 Dòng Tin Nóng Mới Nhất ({len(articles)} bài)</div><div class="panel-subtitle">Nhấn trực tiếp vào bất kỳ dòng tin nào để chọn làm ngữ cảnh cho Xưởng Biên Tập AI</div>')
            feed_rows = [
                {"#": i + 1, "Tiêu đề bài báo": a.get("title", ""), "Nguồn": a.get("source", ""), "Giờ đăng": _format_vn_time(a.get("published_at", ""))}
                for i, a in enumerate(articles)
            ]
            ev = st.dataframe(
                feed_rows, width="stretch", hide_index=True, height=345, on_select="rerun", selection_mode="single-row", key=f"rss_table_{topic_key}",
                column_config={
                    "#": st.column_config.NumberColumn("#", width="small"),
                    "Tiêu đề bài báo": st.column_config.TextColumn("Tiêu đề bài báo", width="large"),
                    "Nguồn": st.column_config.TextColumn("Nguồn", width="small"),
                    "Giờ đăng": st.column_config.TextColumn("Giờ đăng", width="small"),
                },
            )
            sel = ev.selection.rows if hasattr(ev, "selection") else []
            if sel and 0 <= int(sel[0]) < len(articles) and int(sel[0]) != st.session_state.selected_article_idx:
                st.session_state.selected_article_idx = int(sel[0])
                st.rerun()

    selected_article = articles[st.session_state.selected_article_idx]
    with col_detail:
        with st.container(border=True):
            render_clean_html('<div class="panel-title">🔎 Chi Tiết Tin Gốc Đang Chọn</div><div class="panel-subtitle">Tài liệu tham chiếu tính Cosine Similarity &amp; sinh nội dung AI</div>')
            thumb, link = selected_article.get("thumbnail_url", ""), selected_article.get("link", "")
            img_block = f'<img class="spotlight-img" src="{html.escape(thumb)}" alt="Thumbnail" onerror="this.style.display=\'none\'"/>' if is_valid_http_url(thumb) else ""
            link_html = f'<a href="{html.escape(link)}" target="_blank" rel="noopener noreferrer" style="font-size:0.78rem;font-weight:700;color:#4F46E5;text-decoration:none;">Đọc bài gốc ↗</a>' if is_valid_http_url(link) else ""
            render_clean_html(
                f'<div class="spotlight-card">{img_block}<div class="spotlight-body">'
                f'<div class="spotlight-meta"><span class="pill-badge">{html.escape(selected_article.get("source", "Báo chí"))}</span>'
                f'<span>·</span><span>{html.escape(_format_vn_time(selected_article.get("published_at", "")))}</span><span>·</span><span>#{st.session_state.selected_article_idx + 1}</span></div>'
                f'<div class="spotlight-title">{html.escape(selected_article.get("title", ""))}</div>'
                f'<div class="spotlight-summary">{html.escape(selected_article.get("summary", "") or "Không có mô tả chi tiết.")}</div>'
                f'<div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid #E2E8F0;padding-top:0.65rem;">'
                f'<span style="font-size:0.75rem;color:#64748B;">Chuyển sang <strong>Tab 2</strong> để biên tập AI</span>{link_html}</div></div></div>'
            )
    return selected_article


def _render_interactive_social_preview(raw_content: str, platform: str, tags: List[str], thumb_url: str) -> None:
    """Widget xem trước bài đăng tương tác (Desktop/Mobile, Sao chép, auto-resize iframe)."""
    missing = [t for t in tags if t and t not in raw_content]
    full_copy = f"{raw_content}\n\n{' '.join(missing)}".strip() if missing else raw_content
    safe_body = html.escape(raw_content).replace("\n", "<br/>")
    tags_html = f'<div class="tags">{" ".join(html.escape(t) for t in missing)}</div>' if missing else ""
    img_html = f'<div class="media-box"><img src="{html.escape(thumb_url)}" alt="Ảnh minh họa" onload="syncHeight()" onerror="this.parentElement.style.display=\'none\';syncHeight()"/></div>' if is_valid_http_url(thumb_url) else ""
    badge = "Facebook" if platform == "facebook" else "Threads"
    sub_meta = "Vừa xong · 🌐 Công khai" if platform == "facebook" else "@trangtinxuhuong · Vừa xong"
    actions = "<span>👍 Thích</span><span>💬 Bình luận</span><span>↗️ Chia sẻ</span>" if platform == "facebook" else "<span>❤️ Thích</span><span>💬 Trả lời</span><span>🔁 Đăng lại</span><span>↗️ Chia sẻ</span>"
    copy_json = json.dumps(full_copy, ensure_ascii=True).replace("</", "<\\/")
    need_col = len(raw_content) > 360 or raw_content.count("\n") >= 5
    toggle = '<button class="more-btn" id="toggleBtn" onclick="toggleMore()">Xem thêm</button>' if need_col else ""
    est_h = (520 if is_valid_http_url(thumb_url) else 255) + min(180, max(0, (len(raw_content) // 90) * 18))

    preview_html = (
        """<!DOCTYPE html><html><head><meta charset="utf-8"/><style>*{box-sizing:border-box;font-family:'Plus Jakarta Sans',-apple-system,sans-serif}html,body{margin:0;padding:0;background:transparent;color:#0F172A;overflow:hidden}.toolbar{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;flex-wrap:wrap}.mode-group{display:inline-flex;background:#F1F5F9;border:1px solid #E2E8F0;border-radius:10px;padding:3px;gap:3px}.mode-btn{border:none;background:transparent;color:#64748B;font-size:12px;font-weight:700;padding:5px 12px;border-radius:7px;cursor:pointer;transition:all .15s}.mode-btn.active{background:#FFF;color:#4F46E5;box-shadow:0 1px 2px rgba(15,23,42,.08)}.copy-btn{border:1px solid #C7D2FE;background:#EEF2FF;color:#4338CA;font-size:12px;font-weight:700;padding:6px 13px;border-radius:9px;cursor:pointer;transition:all .15s}.copy-btn:hover{background:#E0E7FF}.copy-btn.copied{background:#ECFDF5;border-color:#A7F3D0;color:#059669}.card-wrap{display:flex;justify-content:center;width:100%}.preview-card{width:100%;background:#FFF;border:1px solid #E2E8F0;border-radius:14px;padding:15px 16px 12px;box-shadow:0 2px 6px rgba(15,23,42,.04);transition:max-width .22s}.preview-card.mobile{max-width:375px;border-radius:18px;box-shadow:0 8px 24px rgba(15,23,42,.08)}.header{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}.author-row{display:flex;align-items:center;gap:10px}.avatar{width:38px;height:38px;border-radius:50%;background:linear-gradient(135deg,#4F46E5,#06B6D4);color:#FFF;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:13px}.name{font-weight:700;font-size:13.5px;color:#0F172A;line-height:1.25}.meta{font-size:11.5px;color:#64748B}.plat-pill{font-size:11px;font-weight:700;padding:3px 10px;border-radius:999px;background:#EEF2FF;color:#4F46E5;border:1px solid #C7D2FE}.body-text{font-size:13.5px;line-height:1.65;color:#1E293B;word-break:break-word}.body-text.collapsed{display:-webkit-box;-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}.more-btn{margin-top:4px;border:none;background:none;padding:0;color:#4F46E5;font-weight:700;font-size:12.5px;cursor:pointer}.tags{margin-top:8px;color:#4F46E5;font-size:12.5px;font-weight:600}.media-box{margin-top:11px;border-radius:11px;overflow:hidden;border:1px solid #E2E8F0;background:#F8FAFC;display:flex;justify-content:center;align-items:center}.media-box img{width:100%;height:auto;max-height:360px;object-fit:contain;display:block;background:#F8FAFC}.preview-card.mobile .media-box img{max-height:260px}.actions{display:flex;justify-content:space-around;margin-top:12px;padding-top:9px;border-top:1px solid #F1F5F9;font-size:12px;font-weight:600;color:#64748B}</style></head><body>"""
        f"""<div class="toolbar"><div class="mode-group"><button class="mode-btn active" id="btnDesk" onclick="setMode('desktop')">🖥️ Desktop</button><button class="mode-btn" id="btnMob" onclick="setMode('mobile')">📱 Mobile</button></div><button class="copy-btn" id="btnCopy" onclick="copyText()">📋 Sao chép bài đăng</button></div>"""
        f"""<div class="card-wrap"><div class="preview-card" id="card"><div class="header"><div class="author-row"><div class="avatar">AI</div><div><div class="name">Trang Tin Xu Hướng</div><div class="meta">{html.escape(sub_meta)}</div></div></div><span class="plat-pill">{badge}</span></div><div class="{"body-text collapsed" if need_col else "body-text"}" id="bodyText">{safe_body}</div>{toggle}{tags_html}{img_html}<div class="actions">{actions}</div></div></div>"""
        f"""<script>const COPY_TEXT={copy_json};function syncHeight(){{try{{const h=Math.ceil(document.documentElement.scrollHeight)+8;if(window.frameElement&&h>120){{window.frameElement.style.height=h+'px';window.frameElement.setAttribute('height',h);}}}}catch(e){{}}}}function setMode(m){{document.getElementById('card').classList.toggle('mobile',m==='mobile');document.getElementById('btnDesk').classList.toggle('active',m==='desktop');document.getElementById('btnMob').classList.toggle('active',m==='mobile');setTimeout(syncHeight,60);}}function toggleMore(){{const el=document.getElementById('bodyText'),btn=document.getElementById('toggleBtn');if(!el||!btn)return;const c=el.classList.toggle('collapsed');btn.textContent=c?'Xem thêm':'Thu gọn';setTimeout(syncHeight,30);}}async function copyText(){{const btn=document.getElementById('btnCopy');let ok=false;try{{if(navigator.clipboard&&window.isSecureContext){{await navigator.clipboard.writeText(COPY_TEXT);ok=true;}}}}catch(e){{}}if(!ok){{const ta=document.createElement('textarea');ta.value=COPY_TEXT;ta.style.position='fixed';ta.style.opacity='0';document.body.appendChild(ta);ta.select();try{{ok=document.execCommand('copy');}}catch(e){{}}document.body.removeChild(ta);}}btn.textContent=ok?'✅ Đã sao chép bài đăng!':'⚠️ Không thể sao chép tự động';btn.classList.toggle('copied',ok);setTimeout(()=>{{btn.textContent='📋 Sao chép bài đăng';btn.classList.remove('copied');}},2200);}}window.addEventListener('load',()=>{{syncHeight();setTimeout(syncHeight,160);}});window.addEventListener('resize',syncHeight);</script></body></html>"""
    )
    components.html(preview_html, height=est_h, scrolling=False)


def render_post_editor_panel(selected_article: Optional[Dict[str, Any]]) -> Tuple[str, Dict[str, Any]]:
    """Render cột trái Tab 2: Cấu hình nền tảng/phong cách, nút AI viết bài & Live Social Preview."""
    with st.container(border=True):
        render_clean_html('<div class="panel-title">✍️ Xưởng Biên Tập Bài Đăng AI</div><div class="panel-subtitle">Chọn nền tảng xuất bản, biên soạn tự động từ Gemini 4 Hydrogen và kiểm soát dung lượng trực quan</div>')
        if selected_article:
            st.caption(f"📰 **Nguồn tin đang chọn:** {selected_article.get('title', '')[:95]}")
            draft_art = st.session_state.get("active_draft_article")
            if draft_art and str(st.session_state.get("editorial_editor_textarea", "")).strip():
                d_key, s_key = draft_art.get("link") or draft_art.get("title", ""), selected_article.get("link") or selected_article.get("title", "")
                if d_key and s_key and d_key != s_key:
                    st.caption(f"📌 Đang giữ điểm bản nháp theo bài: *{str(draft_art.get('title', ''))[:75]}* (bấm **✨ Soạn Bài Viết Tối Ưu** để tạo bài mới cho tin vừa chọn).")
        else:
            st.info("Chưa có tin gốc nào được chọn. Hãy vào Tab 1 để tải RSS hoặc tự soạn thảo bên dưới.")

        c_plat, c_style = st.columns([5, 7], gap="small")
        with c_plat:
            pkeys = list(PLATFORM_LABELS.keys())
            platform = st.selectbox("Nền tảng mạng xã hội", options=pkeys, index=pkeys.index(st.session_state.social_platform) if st.session_state.social_platform in pkeys else 0, format_func=lambda k: PLATFORM_LABELS[k], key="editorial_platform_selector")
            st.session_state.social_platform = platform
        with c_style:
            skeys = list(STYLE_LABELS.keys())
            style = st.selectbox("Phong cách giọng văn", options=skeys, index=skeys.index(st.session_state.editorial_style) if st.session_state.editorial_style in skeys else 0, format_func=lambda k: STYLE_LABELS[k], key="editorial_style_selector")
            st.session_state.editorial_style = style

        if st.button("✨ Soạn Bài Viết Tối Ưu", type="primary", key="btn_script_action", width="stretch"):
            if not selected_article:
                st.warning("Vui lòng chọn 1 bài báo ở Tab 1 trước khi gọi AI biên tập.")
            else:
                with st.spinner(f"Đang biên soạn bài đăng {PLATFORM_LABELS[platform]} bằng Gemini 4 Hydrogen..."):
                    try:
                        res = generate_social_post(title=selected_article.get("title", ""), summary=selected_article.get("summary", ""), platform=platform, style=style)
                        src_full = f"{selected_article.get('title', '')} {selected_article.get('summary', '')}".strip()
                        res["_source_key"] = selected_article.get("link") or selected_article.get("title", "")
                        st.session_state.v1_post = res
                        st.session_state.v1_eval = evaluate_post(res, src_full, platform=platform)
                        st.session_state.v2_post = st.session_state.v2_eval = None
                        st.session_state.active_draft_article = {k: selected_article.get(k, "") for k in ("title", "summary", "link", "thumbnail_url", "source")}
                        st.session_state.editorial_editor_textarea = res.get("full_post", "")
                        st.toast(f"Đã biên soạn xong ({res.get('model_name', 'Gemini')})!", icon="✨")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi khi gọi AI Gateway: {exc}")

        current_post = st.session_state.get("v2_post") or st.session_state.get("v1_post") or {}
        content = st.text_area(
            "Nội dung bài đăng (chỉnh sửa trực tiếp — điểm XAI tự động đồng bộ):", height=265, key="editorial_editor_textarea",
            placeholder="Nhấn nút '✨ Soạn Bài Viết Tối Ưu' phía trên hoặc tự nhập bài đăng Facebook / Threads của bạn...",
        )
        wc, cc = len(content.split()), len(content)
        lo, hi = (35, 85) if platform == "threads" else (75, 220)
        bar_col = "#10B981" if lo <= wc <= hi else ("#F59E0B" if wc > 0 else "#CBD5E1")
        render_clean_html(
            f'<div style="display:flex;justify-content:space-between;align-items:center;font-size:0.75rem;color:#64748B;margin-top:-0.25rem;margin-bottom:0.35rem;">'
            f'<span>Độ dài: <strong style="color:#0F172A;font-family:\'JetBrains Mono\',monospace;">{wc} từ</strong> · {cc} ký tự</span>'
            f'<span>Ngưỡng vàng {platform.capitalize()}: <strong>{lo}–{hi} từ</strong></span></div>'
            f'<div class="wc-bar-track"><div class="wc-bar-fill" style="width:{min(100, int((wc / hi) * 100))}%;background:{bar_col};"></div></div>'
        )
        if content.strip():
            render_clean_html('<div style="font-size:0.78rem;font-weight:700;color:#475569;margin:0.85rem 0 0.45rem;text-transform:uppercase;letter-spacing:0.04em;">👁️ Xem Trước Bài Đăng Thực Tế</div>')
            p_art = st.session_state.get("active_draft_article") or selected_article
            _render_interactive_social_preview(content.strip(), platform, current_post.get("hashtags", []) if current_post else [], p_art.get("thumbnail_url", "") if isinstance(p_art, dict) else "")
    return content, current_post
