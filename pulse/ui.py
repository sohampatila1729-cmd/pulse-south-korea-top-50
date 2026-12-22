"""Shared visual elements for the seven analysis views."""
from html import escape
import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PURPLE, TEAL, GOLD, PINK = "#B49AFF", "#5EDBCB", "#FFC579", "#FA94BB"
COLORS = [PURPLE, TEAL, GOLD, PINK]


def html(value):
    st.markdown(value, unsafe_allow_html=True)


def fmt(value, spec=".1f", suffix=""):
    return "—" if pd.isna(value) else format(value, spec) + suffix


def header(title, subtitle, start, end):
    html(f'<div class="top"><div class="market"><b></b>SOUTH KOREA &nbsp;/&nbsp; TOP 50</div>'
         f'<div class="dates">{start:%d %b %Y} &nbsp; — &nbsp; {end:%d %b %Y}</div></div>'
         f'<div class="heading">{escape(title)}</div><div class="subtitle">{escape(subtitle)}</div>')


def metrics(*items):
    html('<div class="metrics">' + "".join(
        f'<div class="tile"><div class="label"><i style="background:{color}"></i>{escape(label)}</div>'
        f'<div class="number">{escape(str(value))}</div><div class="note">{escape(note)}</div></div>'
        for color, (label, value, note) in zip(COLORS, items)) + '</div>')


def panel(key):
    return st.container(key="panel" + key)


def title(name, detail=""):
    html(f'<div class="panel-title">{escape(name)}</div><div class="panel-desc">{escape(detail)}</div>')


def insight(label, message):
    html(f'<div class="callout"><strong>{escape(label)}</strong> &nbsp; {escape(message)}</div>')


def chart(fig, key, height=300, **overrides):
    args = dict(height=height, margin=dict(l=4, r=10, t=12, b=4),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Arial, sans-serif", size=12, color="#AAADC4"),
                hoverlabel=dict(bgcolor="#26283A", font_color="#F8F8FF"),
                legend=dict(orientation="h", y=1.04, x=0, yanchor="bottom", font_size=12),
                hovermode="x unified", dragmode=False)
    args.update(overrides)
    fig.update_layout(**args)
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True, ticklen=6, tickcolor="rgba(0,0,0,0)")
    fig.update_yaxes(gridcolor="#292C3B", zeroline=False, automargin=True, nticks=6)
    st.plotly_chart(fig, theme=None, key=key, width="stretch",
                    config={"displayModeBar":False, "scrollZoom":False, "responsive":True})


def line(x, y, label, color, *, fill=False, step=False):
    return go.Scatter(x=x, y=y, name=label, mode="lines+markers" if len(x) < 25 else "lines",
                      line=dict(width=2.6, color=color, shape="hv" if step else "linear"),
                      fill="tozeroy" if fill else None, fillcolor="rgba(164,131,255,.115)",
                      marker=dict(size=6), hovertemplate="%{y}<extra></extra>")


def ranked(frame, covers, metric, decimals=0):
    blocks = []
    for rank, r in enumerate(frame.head(5).to_dict("records"), 1):
        url = covers.get(r["track_id"], "")
        background = f"url('{url}')," if re.fullmatch(r"https://i\.scdn\.co/image/[a-zA-Z0-9]+", str(url)) else ""
        color = COLORS[(rank - 1) % 4]
        fallback = f"radial-gradient(circle, #151722 7%, {color} 8% 18%, #171824 20% 39%, #302d44 40% 45%, #141622 47% 58%, transparent 60%),linear-gradient(135deg,{color},#35314c)"
        blocks.append(f'<div class="rankrow"><span class="ord">{rank:02d}</span>'
                      f'<div class="art" style="background-image:{background}{fallback}"></div>'
                      f'<div class="tracklabel"><b title="{escape(r["song"])}">{escape(r["song"])}</b>'
                      f'<small>{escape(r["artist"])}</small></div>'
                      f'<div class="badge">{r[metric]:.{decimals}f}</div></div>')
    if blocks:
        html('<div>' + ''.join(blocks) + '</div>')
    else:
        st.caption("No tracks qualify for this ranking.")


def download(frame, name, label):
    st.download_button(label, frame.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8-sig"),
                       file_name="pulse_" + name + ".csv", mime="text/csv", key="export_" + name,
                       icon=":material/download:", on_click="ignore", disabled=frame.empty)


def table(frame, labels, key, height=310, export=None):
    if frame.empty:
        st.caption("No matching records for this table.")
        return
    view = frame[list(labels)].rename(columns=labels).copy()
    # Keep date and score columns typed for chronological and numeric sorting.
    config = {col: st.column_config.DateColumn(format="DD MMM YYYY")
              for col in view.select_dtypes(include=["datetime"])}
    if "Momentum" in view:
        config["Momentum"] = st.column_config.NumberColumn(
            format="%.2f", help="A dash means coverage ended before the run could be scored.")
    st.dataframe(view.round(2), hide_index=True, width="stretch", height=min(height, 39 + 35*len(view)),
                 column_config=config, placeholder="—", key="tbl_" + key)
    download(frame if export is None else export, key, "Download CSV")
