"""Hệ thống phân tích xu hướng & tối ưu bài đăng AI — Main Entry Point (Swiss Bento Light)."""

from pathlib import Path
import sys
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)
_ROOT_STR = str(PROJECT_ROOT)
if not sys.path or sys.path[0] != _ROOT_STR:
    sys.path.insert(0, _ROOT_STR)

import streamlit as st

from app.components.curator import load_experiment_history, render_curator_panel, render_experiment_lab_tab
from app.components.editor import (
    get_current_trend_context,
    init_studio_state,
    render_post_editor_panel,
    render_trend_radar_tab,
)
from app.components.header import render_kpi_ribbon, render_studio_header
from app.components.styles import apply_studio_styles
from app.components.utils import resolve_active_evaluation


def main() -> None:
    st.set_page_config(
        page_title="The Pulse Studio · AI Phân Tích Xu Hướng & Tối Ưu Viral",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    apply_studio_styles()
    init_studio_state()

    topic_key, articles, trend_data, selected_article = get_current_trend_context()
    history = load_experiment_history()

    v1_post = st.session_state.get("v1_post")
    v2_post = st.session_state.get("v2_post")
    platform = st.session_state.get("social_platform", "facebook")

    render_studio_header(has_draft=v1_post is not None, has_refined=v2_post is not None)

    active_content = st.session_state.get("post_editor_text", "")
    active_eval, prev_v1_eval = resolve_active_evaluation(
        active_content,
        selected_article,
        platform,
        v1_post=v1_post,
        v2_post=v2_post,
        v1_eval=st.session_state.get("v1_eval"),
        v2_eval=st.session_state.get("v2_eval"),
    )
    render_kpi_ribbon(
        trend_data=trend_data,
        articles=articles,
        active_eval=active_eval if active_content.strip() else None,
        v1_eval=prev_v1_eval,
        history=history,
    )

    tab_radar, tab_studio, tab_lab = st.tabs([
        "📡 1. Radar Xu Hướng & NLP",
        "✍️ 2. Xưởng Biên Tập & Ban Giám Tuyển",
        "🧪 3. Phòng Thử Nghiệm Đối Chứng",
    ])
    with tab_radar:
        render_trend_radar_tab(topic_key, articles, trend_data)
    with tab_studio:
        col_editor, col_curator = st.columns([1.08, 1.0], gap="medium")
        with col_editor:
            content, post_data = render_post_editor_panel(selected_article, topic_key)
        with col_curator:
            render_curator_panel(content, selected_article, topic_key, post_data)
    with tab_lab:
        render_experiment_lab_tab()


if __name__ == "__main__":
    main()
