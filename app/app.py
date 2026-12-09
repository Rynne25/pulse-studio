"""Hệ thống phân tích xu hướng & tối ưu bài đăng AI — Main Entry Point (Swiss Bento Light)."""

from pathlib import Path
import sys
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from app.components.curator import load_experiment_history, render_curator_panel, render_experiment_lab_tab
from app.components.editor import get_current_trend_context, render_post_editor_panel, render_trend_radar_tab
from app.components.header import render_kpi_ribbon, render_masthead
from app.components.styles import apply_studio_styles
from app.components.utils import resolve_active_evaluation

st.set_page_config(
    page_title="The Pulse Studio · Phân Tích Xu Hướng & Tối Ưu Bài Đăng AI",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def main() -> None:
    apply_studio_styles()
    topic_key, articles, trend_data, selected_article = get_current_trend_context()

    if "experiment_history" not in st.session_state:
        st.session_state.experiment_history = load_experiment_history()

    draft_text = str(st.session_state.get("editorial_editor_textarea", "")).strip()
    has_draft = bool(draft_text)
    has_v2 = st.session_state.get("v2_eval") is not None
    step = 3 if has_v2 else (2 if has_draft else 1)

    active_eval, _ = resolve_active_evaluation(
        content=draft_text,
        selected_article=selected_article,
        platform=st.session_state.get("social_platform", "facebook"),
        v1_post=st.session_state.get("v1_post"),
        v1_eval=st.session_state.get("v1_eval"),
        v2_post=st.session_state.get("v2_post"),
        v2_eval=st.session_state.get("v2_eval"),
        active_draft_article=st.session_state.get("active_draft_article"),
    )

    render_masthead(current_step=step)
    render_kpi_ribbon(
        articles=articles,
        trend_data=trend_data,
        active_eval=active_eval if has_draft else None,
        v1_eval=st.session_state.get("v1_eval") if has_draft else None,
        v2_eval=st.session_state.get("v2_eval") if has_draft else None,
        experiment_history=st.session_state.get("experiment_history", []),
    )

    tab_radar, tab_studio, tab_lab = st.tabs([
        "📡 1. Radar Xu Hướng & NLP",
        "✍️ 2. Xưởng Biên Tập & Giám Tuyển AI",
        "📊 3. Phòng Thử Nghiệm & Đối Chứng",
    ])
    with tab_radar:
        selected_article = render_trend_radar_tab(topic_key, articles, trend_data)
    with tab_studio:
        col_editor, col_curator = st.columns([6.4, 5.6], gap="large")
        with col_editor:
            content, post_data = render_post_editor_panel(selected_article)
        with col_curator:
            render_curator_panel(content, selected_article, topic_key, post_data)
    with tab_lab:
        render_experiment_lab_tab()


if __name__ == "__main__":
    main()
