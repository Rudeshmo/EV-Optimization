"""Shared dashboard configuration and sidebar context."""

from __future__ import annotations

import streamlit as st


def init_page(title: str, *, page_icon: str = "⚡") -> None:
    st.markdown(
        """
        <style>
        :root { --ev-green: #0b7a66; --ev-ink: #17332e; --ev-muted: #62736f; }
        .block-container { padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1480px; }
        [data-testid="stSidebar"] { border-right: 1px solid #e5ece9; }
        [data-testid="stMetric"] { border: 1px solid #e4ece8; border-radius: 14px; padding: 14px 16px; background: #ffffff; }
        .ev-eyebrow { color: var(--ev-green); letter-spacing: .11em; text-transform: uppercase; font-weight: 700; font-size: .72rem; }
        .ev-note { color: var(--ev-muted); font-size: .9rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f"<div class='ev-eyebrow'>{page_icon} {title}</div>", unsafe_allow_html=True)
    render_sidebar()


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("<div class='ev-eyebrow'>EVOPT · Chennai</div>", unsafe_allow_html=True)
        st.markdown("## Charging network lab")
        st.caption("Placement · routing · traffic scenarios")
        st.divider()
        st.info("Demand and trips in the current demo are synthetic.", icon="ℹ️")
        st.caption("Road data: OpenStreetMap · bounded Chennai study area")
