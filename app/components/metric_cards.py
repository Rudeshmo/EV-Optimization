"""Small helpers for consistent KPI rows."""

from __future__ import annotations

from collections.abc import Sequence

import streamlit as st


def render_metrics(items: Sequence[tuple[str, str, str]]) -> None:
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items, strict=True):
        column.metric(label, value, help=help_text)
