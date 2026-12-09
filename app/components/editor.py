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
from src.rss.scraper import RSS_CONFIG, clear_rss_cache, fetch_trending_news

logger = logging.getLogger(__name__)
TOPIC_LABELS = {k: str(v.get("name", k)) for k, v in RSS_CONFIG.items()}
DEFAULT_TOPIC_KEY = next(iter(RSS_CONFIG.keys()), "CongNghe")
STYLE_OPTIONS = {
    "trend": "🔥 Bắt trend & viral",
    "deep": "💡 Phân tích chuyên sâu",
    "brief": "⚡ Tin vắn cô đọng",
}


def _format_pub_time(raw_time: str) -> str:
    if not raw_time:
        return "Vừa xong"
    try:
        dt = parsedate_to_datetime(raw_time)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone(timedelta(hours=7)))
        return dt.strftime("%H:%M · %d/%m")
    except Exception:
        return raw_time[:16]


def init_studio_state() -> None:
    """Khởi tạo các khóa session_state cốt lõi dùng chung giữa 3 Tab."""
    defaults: Dict[str, Any] = {
        "editorial_topic": DEFAULT_TOPIC_KEY,
        "selected_article_idx": 0,
        "social_platform": "facebook",
        "social_style": "trend",
        "v1_post": None,
        "v1_eval": None,
        "v2_post": None,
        "v2_eval": None,
        "post_editor_text": "",
        "active_draft_article": None,
        "active_draft_topic": None,
        "cached_articles": {},
        "trend_cache": {},
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def load_topic_data(topic_key: str, force_refresh: bool = False) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Tải RSS + chạy TF-IDF/Sentiment, lưu cache theo session & TTL."""
    init_studio_state()
    if force_refresh:
        clear_rss_cache()
        st.session_state["cached_articles"].pop(topic_key, None)
        st.session_state["trend_cache"].pop(topic_key, None)

    articles = st.session_state["cached_articles"].get(topic_key)
    if articles is None:
        articles = fetch_trending_news(topic=topic_key, limit=15)
        st.session_state["cached_articles"][topic_key] = articles

    trend_data = st.session_state["trend_cache"].get(topic_key)
    if trend_data is None:
        trend_data = extract_trending_topics(articles, top_n=8)
        st.session_state["trend_cache"][topic_key] = trend_data
    return articles, trend_data


def get_current_trend_context() -> Tuple[str, List[Dict[str, Any]], Dict[str, Any], Optional[Dict[str, Any]]]:
    """Trả về (topic_key, articles, trend_data, selected_article) đồng bộ xuyên suốt 3 Tab."""
    init_studio_state()
    topic_key = st.session_state.get("editorial_topic", DEFAULT_TOPIC_KEY)
    if topic_key not in RSS_CONFIG:
        topic_key = DEFAULT_TOPIC_KEY
        st.session_state["editorial_topic"] = topic_key

    articles, trend_data = load_topic_data(topic_key)
    idx = int(st.session_state.get("selected_article_idx", 0))
    if not articles:
        return topic_key, [], trend_data, None
    if idx < 0 or idx >= len(articles):
        idx = 0
        st.session_state["selected_article_idx"] = 0
    return topic_key, articles, trend_data, articles[idx]


def render_trend_radar_tab(topic_key: str, articles: List[Dict[str, Any]], trend_data: Dict[str, Any]) -> None:
    """TAB 1: Chọn chủ đề, Top từ khóa TF-IDF, Donut Sắc Thái & Bảng tin + Đọc nhanh."""
    with st.container(border=True):
        c_title, c_topic, c_refresh = st.columns([2.2, 1.35, 0.75], gap="small")
        with c_title:
            render_clean_html(
                '<div class="panel-title">📡 Radar Xu Hướng Báo Chí &amp; Mạng Xã Hội</div>'
                '<div class="panel-subtitle">Theo dõi dòng tin tức thời gian thực và khai phá cụm chủ đề nóng bằng TF-IDF N-grams</div>'
            )
        with c_topic:
            keys = list(RSS_CONFIG.keys())
            picked = st.selectbox(
                "Lĩnh vực", options=keys, index=keys.index(topic_key) if topic_key in keys else 0,
                format_func=lambda k: TOPIC_LABELS.get(k, k), label_visibility="collapsed", key="topic_selector_tab1",
            )
            if picked != topic_key:
                st.session_state["editorial_topic"] = picked
                st.session_state["selected_article_idx"] = 0
                st.session_state.pop(f"_last_tbl_sel_{picked}", None)
                st.session_state.pop(f"quick_pick_{picked}", None)
                st.rerun()
        with c_refresh:
            if st.button("🔄 Làm mới RSS", key="btn_refresh_rss", width="stretch"):
                load_topic_data(topic_key, force_refresh=True)
                st.session_state["selected_article_idx"] = 0
                st.session_state.pop(f"_last_tbl_sel_{topic_key}", None)
                st.session_state.pop(f"quick_pick_{topic_key}", None)
                st.toast("Đã cập nhật dòng tin RSS mới nhất!", icon="📡")
                st.rerun()

    col_kw, col_sent = st.columns([1.45, 1.0], gap="medium")
    with col_kw, st.container(border=True):
        render_clean_html(
            '<div class="panel-title">🔥 Top Từ Khóa Xu Hướng (TF-IDF N-grams)</div>'
            '<div class="panel-subtitle">Xếp hạng cụm từ ghép tiếng Việt nổi bật — rê chuột để xem chi tiết trọng số</div>'
        )
        top_kws = trend_data.get("keywords") or trend_data.get("top_keywords") or []
        if top_kws:
            components.html(build_keywords_bi_html(top_kws), height=325, scrolling=False)
        else:
            st.info("Chưa đủ dữ liệu để trích xuất từ khóa TF-IDF.")

    with col_sent, st.container(border=True):
        sent = trend_data.get("sentiment", {})
        tone = html.escape(str(trend_data.get("overall_tone", "Trung lập")))
        render_clean_html(
            '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;flex-wrap:wrap;">'
            '<div><div class="panel-title">🎭 Phân Bố Sắc Thái Dư Luận</div>'
            '<div class="panel-subtitle">Định lượng cảm xúc — rê chuột vào biểu đồ hoặc thẻ bên dưới</div></div>'
            f'<span style="background:#EEF2FF;color:#4338CA;font-size:0.72rem;font-weight:700;padding:4px 10px;border-radius:999px;border:1px solid #C7D2FE;">{tone}</span></div>'
        )
        components.html(build_sentiment_bi_html(sent), height=300, scrolling=False)

    with st.container(border=True):
        render_clean_html(
            '<div class="panel-title">🗞️ Kho Bài Báo Xu Hướng &amp; Đọc Nhanh Nguồn Tin</div>'
            '<div class="panel-subtitle">Bấm chọn trực tiếp một dòng trong bảng hoặc qua ô chọn nhanh — bài báo bên phải sẽ tự động đồng bộ sang Tab 2</div>'
        )
        if not articles:
            st.warning("Chưa tải được bài báo nào từ nguồn RSS hiện tại.")
            return

        col_tbl, col_reader = st.columns([1.42, 1.0], gap="medium")
        with col_tbl:
            rows = [
                {
                    "STT": i,
                    "Tiêu đề bài báo": a.get("title", ""),
                    "Nguồn": a.get("source", ""),
                    "Thời gian": _format_pub_time(str(a.get("published_at") or a.get("published") or "")),
                }
                for i, a in enumerate(articles, start=1)
            ]
            event = st.dataframe(
                rows, width="stretch", hide_index=True, height=345, on_select="rerun", selection_mode="single-row",
                column_config={
                    "STT": st.column_config.NumberColumn("#", width="small"),
                    "Tiêu đề bài báo": st.column_config.TextColumn("Tiêu đề bài báo", width="large"),
                    "Nguồn": st.column_config.TextColumn("Nguồn", width="small"),
                    "Thời gian": st.column_config.TextColumn("Thời gian", width="small"),
                },
                key=f"news_table_{topic_key}",
            )
            last_tbl_key = f"_last_tbl_sel_{topic_key}"
            pick_key = f"quick_pick_{topic_key}"
            sel_rows = event.selection.rows if event and hasattr(event, "selection") else []
            tbl_sel = int(sel_rows[0]) if sel_rows else None
            if tbl_sel is not None and tbl_sel != st.session_state.get(last_tbl_key):
                st.session_state[last_tbl_key] = tbl_sel
                st.session_state["selected_article_idx"] = tbl_sel
                st.session_state[pick_key] = tbl_sel
                st.rerun()
            elif tbl_sel is None and st.session_state.get(last_tbl_key) is not None:
                st.session_state[last_tbl_key] = None

            cur_idx = int(st.session_state.get("selected_article_idx", 0))
            if cur_idx < 0 or cur_idx >= len(articles):
                cur_idx = 0
                st.session_state["selected_article_idx"] = 0
            if pick_key not in st.session_state or not (0 <= int(st.session_state[pick_key]) < len(articles)):
                st.session_state[pick_key] = cur_idx

            picked_idx = st.selectbox(
                "Chọn nhanh bài báo", options=list(range(len(articles))),
                format_func=lambda i: f"#{i + 1} · {articles[i].get('title', '')[:78]}",
                label_visibility="collapsed", key=pick_key,
            )
            if int(picked_idx) != cur_idx:
                st.session_state["selected_article_idx"] = int(picked_idx)
                st.rerun()

        with col_reader:
            chosen_idx = int(st.session_state.get("selected_article_idx", 0))
            art = articles[chosen_idx] if 0 <= chosen_idx < len(articles) else articles[0]
            thumb = str(art.get("thumbnail_url", "") or "").strip()
            thumb_html = (
                f'<img class="source-reader-thumb" src="{html.escape(thumb)}" alt="Ảnh minh họa" '
                'referrerpolicy="no-referrer" onerror="this.style.display=\'none\';"/>'
                if is_valid_http_url(thumb) else ""
            )
            link = str(art.get("link", "") or "").strip()
            src_name = html.escape(str(art.get("source", "RSS")))
            pub_str = html.escape(_format_pub_time(str(art.get("published_at") or art.get("published") or "")))
            link_html = (
                f'<div style="display:flex;justify-content:flex-end;padding-top:0.2rem;">'
                f'<a href="{html.escape(link)}" target="_blank" rel="noopener noreferrer" style="color:#4F46E5;text-decoration:none;font-weight:700;font-size:0.78rem;">Đọc bài báo gốc trên {src_name} ↗</a></div>'
                if is_valid_http_url(link) else ""
            )
            render_clean_html(
                '<div class="source-reader-card">'
                '<div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;">'
                f'<span class="source-badge-selected">✅ Tin nguồn #{chosen_idx + 1} · Đã đồng bộ Tab 2</span>'
                f'<span style="font-size:0.74rem;color:#64748B;"><strong>{src_name}</strong> · {pub_str}</span></div>'
                f'{thumb_html}'
                f'<div class="article-quote-title" style="margin-bottom:0;">{html.escape(str(art.get("title", "")))}</div>'
                f'<div class="article-quote-text">{html.escape(str(art.get("summary", "") or "Bài báo chưa có mô tả tóm tắt."))}</div>'
                f'{link_html}</div>'
            )


def _render_interactive_social_preview(content: str, platform: str, hashtags: List[str], image_url: str = "") -> None:
    """Iframe HTML/JS xem trước bài đăng Facebook/Threads có chuyển Desktop/Mobile, Thích & Copy."""
    clean = content.strip()
    if not clean:
        return
    hash_str = " ".join(h if h.startswith("#") else f"#{h}" for h in (hashtags or []) if str(h).strip())
    if hash_str and "#" not in clean:
        full_copy, display = f"{clean}\n\n{hash_str}", clean
    else:
        full_copy, display, hash_str = clean, clean, ""

    body_html = html.escape(display).replace("\n", "<br/>")
    hash_html = f'<div class="tags">{html.escape(hash_str)}</div>' if hash_str else ""
    img_html = (
        f'<div class="media-box"><img id="prevImg" src="{html.escape(image_url)}" alt="preview" '
        'referrerpolicy="no-referrer" onload="syncHeight()" onerror="this.parentElement.style.display=\'none\';syncHeight();"/></div>'
        if is_valid_http_url(image_url) else ""
    )
    is_fb = platform == "facebook"
    accent, pname, handle = ("#1877F2", "Facebook Post", "The Pulse Studio · Vừa xong · 🌐") if is_fb else ("#0F172A", "Threads Post", "@thepulsestudio · Vừa xong")
    copy_json = json.dumps(full_copy, ensure_ascii=False).replace("</", "<\\/")
    height = 540 if img_html else 340

    doc = (
        f"""<!DOCTYPE html><html><head><meta charset="utf-8"/><style>*{{box-sizing:border-box;margin:0;padding:0;font-family:'Plus Jakarta Sans',-apple-system,sans-serif}}html,body{{background:transparent;color:#0F172A;overflow-x:hidden}}#wrap{{padding-bottom:10px}}.toolbar{{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px}}.mode-group{{display:inline-flex;background:#F1F5F9;border-radius:8px;padding:2px;gap:2px}}.mode-btn,.copy-btn{{border:none;border-radius:7px;padding:5px 11px;font-size:11.5px;font-weight:700;cursor:pointer;transition:all .15s}}.mode-btn{{background:transparent;color:#475569}}.mode-btn.active{{background:#FFF;color:#0F172A;box-shadow:0 1px 3px rgba(15,23,42,.1)}}.copy-btn{{background:#EEF2FF;color:#4338CA}}.copy-btn:hover{{background:#E0E7FF}}.card-wrap{{display:flex;justify-content:center}}.preview-card{{width:100%;max-width:560px;background:#FFF;border:1px solid #E2E8F0;border-radius:14px;padding:14px 16px;box-shadow:0 4px 16px rgba(15,23,42,.06);transition:max-width .2s ease}}.preview-card.mobile{{max-width:345px}}.header{{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}}.author-row{{display:flex;align-items:center;gap:10px}}.avatar{{width:36px;height:36px;border-radius:999px;background:linear-gradient(135deg,{accent},#6366F1);color:#FFF;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px}}.name{{font-size:13.5px;font-weight:700;color:#0F172A}}.meta{{font-size:11px;color:#64748B}}.plat-pill{{font-size:10.5px;font-weight:700;padding:3px 9px;border-radius:999px;background:#F1F5F9;color:{accent}}}.post-text{{font-size:13.5px;line-height:1.56;color:#1E293B;word-break:break-word}}.post-text.clamp{{display:-webkit-box;-webkit-line-clamp:6;-webkit-box-orient:vertical;overflow:hidden}}.more-btn{{border:none;background:transparent;color:{accent};font-size:12px;font-weight:700;cursor:pointer;margin-top:4px;display:none}}.tags{{margin-top:8px;font-size:12.5px;font-weight:600;color:{accent}}}.media-box{{margin-top:10px;border-radius:10px;overflow:hidden;border:1px solid #E2E8F0;max-height:240px}}.media-box img{{width:100%;height:220px;object-fit:cover;display:block}}.actions{{margin-top:12px;padding-top:9px;border-top:1px solid #F1F5F9;display:flex;justify-content:space-around;gap:6px}}.act{{border:none;background:transparent;color:#475569;font-size:15px;line-height:1;padding:6px 14px;border-radius:8px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center}}.act:hover{{background:#F8FAFC;color:#0F172A}}.act.liked{{color:#E11D48}}</style></head><body><div id="wrap">"""
        f"""<div class="toolbar"><div class="mode-group"><button class="mode-btn active" id="mDesk">💻 Desktop</button><button class="mode-btn" id="mMob">📱 Mobile</button></div><button class="copy-btn" id="btnCopy">📋 Sao chép bài đăng</button></div>"""
        f"""<div class="card-wrap"><div class="preview-card" id="card"><div class="header"><div class="author-row"><div class="avatar">P</div><div><div class="name">The Pulse Studio</div><div class="meta">{handle}</div></div></div><span class="plat-pill">{pname}</span></div><div class="post-text clamp" id="pt">{body_html}</div><button class="more-btn" id="moreBtn">Xem thêm</button>{hash_html}{img_html}<div class="actions"><button class="act" id="likeBtn" title="Thích" aria-label="Thích">🤍</button><button class="act" title="Bình luận" aria-label="Bình luận">💬</button><button class="act" title="Chia sẻ" aria-label="Chia sẻ">↗️</button></div></div></div></div>"""
        f"""<script>const COPY={copy_json};const wrap=document.getElementById('wrap'),card=document.getElementById('card'),mD=document.getElementById('mDesk'),mM=document.getElementById('mMob'),pt=document.getElementById('pt'),mb=document.getElementById('moreBtn'),lb=document.getElementById('likeBtn'),cp=document.getElementById('btnCopy');let expanded=false;function syncHeight(){{requestAnimationFrame(()=>{{try{{const h=Math.max(260,Math.ceil(wrap.getBoundingClientRect().height)+14);const f=window.frameElement;if(f){{f.style.height=h+'px';f.setAttribute('height',String(h));const pe=f.parentElement;if(pe){{pe.style.height=h+'px';pe.style.minHeight=h+'px';}}const ec=f.closest?f.closest('[data-testid="stElementContainer"]'):null;if(ec){{ec.style.height=h+'px';ec.style.minHeight=h+'px';}}}}}}catch(e){{}}}})}}function updateMore(){{if(expanded){{pt.classList.remove('clamp');mb.style.display='inline-block';mb.textContent='Thu gọn';}}else{{pt.classList.add('clamp');const ov=pt.scrollHeight>pt.clientHeight+4;mb.style.display=ov?'inline-block':'none';mb.textContent='Xem thêm';}}syncHeight();}}mD.onclick=()=>{{card.classList.remove('mobile');mD.classList.add('active');mM.classList.remove('active');setTimeout(updateMore,220);}};mM.onclick=()=>{{card.classList.add('mobile');mM.classList.add('active');mD.classList.remove('active');setTimeout(updateMore,220);}};mb.onclick=()=>{{expanded=!expanded;updateMore();}};let liked=false;lb.onclick=()=>{{liked=!liked;lb.classList.toggle('liked',liked);lb.textContent=liked?'❤️':'🤍';}};cp.onclick=async()=>{{try{{await navigator.clipboard.writeText(COPY);cp.textContent='✅ Đã sao chép!';setTimeout(()=>cp.textContent='📋 Sao chép bài đăng',1800)}}catch(e){{cp.textContent='⚠️ Không thể sao chép'}}}};if(window.ResizeObserver){{new ResizeObserver(syncHeight).observe(wrap);}}updateMore();window.addEventListener('load',syncHeight);</script></body></html>"""
    )
    components.html(doc, height=height, scrolling=True)


def render_post_editor_panel(selected_article: Optional[Dict[str, Any]], topic_key: str) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Cột trái Tab 2: chọn nền tảng & văn phong, tạo bài v1 từ AI, chỉnh sửa trực tiếp & Live Preview."""
    if "_pending_editor_text" in st.session_state:
        st.session_state["post_editor_text"] = str(st.session_state.pop("_pending_editor_text"))

    with st.container(border=True):
        render_clean_html(
            '<div class="panel-title">✍️ Xưởng Biên Tập Bài Đăng AI</div>'
            '<div class="panel-subtitle">Chọn nền tảng xuất bản, biên soạn tự động từ Gemini 4 Hydrogen và kiểm soát dung lượng trực quan</div>'
        )
        if not selected_article:
            st.warning("Chưa có bài báo nguồn. Hãy quay lại Tab 1 để chọn một tin tức xu hướng.")
            return "", None

        art_title = html.escape(str(selected_article.get("title", "")))
        art_src = html.escape(str(selected_article.get("source", "RSS")))
        thumb = str(selected_article.get("thumbnail_url", "") or "").strip()
        thumb_html = (
            f'<img class="article-quote-thumb" src="{html.escape(thumb)}" alt="thumb" '
            'referrerpolicy="no-referrer" onerror="this.style.display=\'none\';"/>'
            if is_valid_http_url(thumb) else ""
        )
        render_clean_html(
            '<div class="article-quote-card">'
            f'{thumb_html}'
            f'<div class="article-quote-body"><div class="article-quote-meta"><span>📰 Tin nguồn đang biên soạn</span><span>·</span><strong>{art_src}</strong></div>'
            f'<div class="article-quote-title">{art_title}</div></div></div>'
        )

        col_plat, col_style = st.columns([1.0, 1.15], gap="small")
        with col_plat:
            cur_plat = st.session_state.get("social_platform", "facebook")
            platform = st.radio(
                "Nền tảng xuất bản", options=["facebook", "threads"], index=0 if cur_plat == "facebook" else 1,
                format_func=lambda p: "📘 Facebook" if p == "facebook" else "🧵 Threads",
                horizontal=True, label_visibility="collapsed", key="platform_radio_tab2",
            )
            st.session_state["social_platform"] = platform
        with col_style:
            style_keys = list(STYLE_OPTIONS.keys())
            cur_style = st.session_state.get("social_style", "trend")
            if cur_style not in STYLE_OPTIONS:
                cur_style = "trend"
                st.session_state["social_style"] = cur_style
            style = st.selectbox(
                "Văn phong", options=style_keys,
                format_func=lambda s: STYLE_OPTIONS[s], label_visibility="collapsed", key="social_style",
            )

        if st.button("✨ Biên Soạn Bài Đăng AI (v1)", type="primary", key="btn_script_action", width="stretch"):
            with st.spinner("Gemini 4 Hydrogen đang biên soạn bản nháp v1..."):
                try:
                    v1_post = generate_social_post(
                        title=str(selected_article.get("title", "")),
                        summary=str(selected_article.get("summary", "")),
                        platform=platform,
                        style=style,
                    )
                    src_full = f"{selected_article.get('title', '')} {selected_article.get('summary', '')}".strip()
                    v1_eval = evaluate_post(v1_post, src_full, platform=platform)
                    st.session_state.update({
                        "v1_post": v1_post, "v1_eval": v1_eval,
                        "v2_post": None, "v2_eval": None,
                        "_pending_editor_text": str(v1_post.get("full_post", "")),
                        "active_draft_article": selected_article, "active_draft_topic": topic_key,
                    })
                    st.toast(f"Đã biên soạn v1 ({v1_eval.get('overall_score', 0.0):.1f}/100)!", icon="✨")
                    st.rerun()
                except Exception as exc:
                    logger.error("Lỗi tạo bài v1: %s", exc)
                    st.error(f"Không thể gọi AI lúc này: {exc}")

        current_post = st.session_state.get("v2_post") or st.session_state.get("v1_post")
        content = st.text_area(
            "Nội dung bài đăng (chỉnh sửa trực tiếp — điểm XAI tự động cập nhật)",
            height=225, placeholder="Bấm '✨ Biên Soạn Bài Đăng AI (v1)' hoặc tự nhập nội dung để Ban Giám Tuyển XAI chấm điểm...",
            key="post_editor_text",
        )
        wc = len(re.findall(r"\b\w+\b", content)) if content.strip() else 0
        if platform == "facebook":
            lo, hi, meter_lbl = (
                (160, 220, "Facebook · Phân tích sâu") if style == "deep"
                else ((90, 140, "Facebook · Tin vắn") if style == "brief" else (95, 180, "Facebook"))
            )
        else:
            lo, hi, meter_lbl = (60, 85, "Threads · Phân tích sâu") if style == "deep" else (35, 85, "Threads")
        bar_col = "#10B981" if lo <= wc <= hi else ("#F59E0B" if wc > 0 else "#CBD5E1")
        fill_pct = min(100.0, (wc / float(hi)) * 100.0) if hi else 0.0
        render_clean_html(
            '<div class="word-meter-wrap">'
            '<div style="display:flex;justify-content:space-between;align-items:center;font-size:0.75rem;color:#64748B;">'
            f'<span>📝 Dung lượng: <strong style="color:#0F172A;">{wc} từ</strong></span>'
            f'<span>Chuẩn {meter_lbl}: <strong>{lo}–{hi} từ</strong></span></div>'
            f'<div class="word-meter-bar-bg"><div class="word-meter-bar-fill" style="width:{fill_pct:.1f}%;background:{bar_col};"></div></div></div>'
        )
        if content.strip():
            render_clean_html(
                '<div style="margin-top:0.75rem;margin-bottom:0.3rem;">'
                '<div class="panel-title">📱 Giao Diện Bài Đăng Thực Tế (Interactive Preview)</div>'
                '<div class="panel-subtitle">Chuyển đổi khung nhìn Desktop/Mobile, tương tác nút Thích và sao chép bài viết</div></div>'
            )
            p_art = st.session_state.get("active_draft_article") or selected_article
            _render_interactive_social_preview(content.strip(), platform, current_post.get("hashtags", []) if current_post else [], p_art.get("thumbnail_url", "") if isinstance(p_art, dict) else "")
    return content, current_post
