"""The seven dashboard views. All event calculations come from the shared engine."""
from datetime import date
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from .dashboard import ROOT, activity, records
from .kpis import album_index, describe, leaderboard
from .ui import (PURPLE, TEAL, GOLD, PINK, COLORS, chart, download, fmt, insight, line, metrics,
                 panel, ranked, table, title)

EVENTS = {"entry_date":"Entry", "song":"Song", "artist":"Artist", "gap_days":"Days out",
          "entry_rank":"Entry rank", "peak_rank_7d":"7-day peak", "momentum":"Momentum"}
KINDS = {"reentry":"Re-entry", "first_observed":"First observation", "boundary":"Open at boundary",
         "history_gap":"After coverage gap"}


def overview(s, start, end, audit):
    c = s.rc
    metrics(("Re-entries", f"{c['events']:,}", f"{c['tracks']} returning tracks"),
            ("Momentum", fmt(c["mean_momentum"]), f"Out of 100 · {c['scored']} scored"),
            ("Median retention", fmt(c["median_retention"], ".0f", " day" if c["median_retention"]==1 else " days"), "From the return date"),
            ("Day 7 retention", fmt(c["retained_day7"], ".1%"), "Estimated share still charting"))
    left, right = st.columns([1.85, 1.15], gap="small")
    with left, panel("activity"):
        title("Chart activity", "Confirmed returns and first observations by entry date")
        units = ["Daily", "Weekly", "Monthly"]
        span = (end - start).days
        unit = st.segmented_control("Group dates", units, default=units[2 if span > 120 else 1 if span > 20 else 0],
                                    key="units", required=True, label_visibility="collapsed")
        data = activity(s, start, end, unit, audit["calendar"])
        fig = go.Figure()
        for i, col in enumerate(["Re-entries", "First observations"]):
            if len(data) == 1:
                fig.add_bar(x=[str(start)], y=data[col], name=col, marker_color=COLORS[i])
            else:
                trace = line(data.index, data[col], col, COLORS[i], fill=i == 0 and unit != "Daily")
                trace.update(connectgaps=False, customdata=data["Comparable days"],
                             hovertemplate="%{y:.0f}<extra></extra>" if unit=="Daily" else "%{y:.0f} · %{customdata} comparable days<extra></extra>")
                fig.add_trace(trace)
        tick_count = min(6, len(data))
        ticks = data.index[[round(i * (len(data)-1) / max(1,tick_count-1)) for i in range(tick_count)]]
        fmt_tick = "%b<br>%Y" if unit=="Monthly" else "%d %b" + ("<br>%Y" if span>180 else "")
        fig.update_xaxes(type="category" if len(data)==1 else "date",
                         tickmode="array", tickvals=[x.strftime("%Y-%m-%d") for x in ticks],
                         ticktext=[x.strftime(fmt_tick) for x in ticks],
                         hoverformat="%b %Y" if unit=="Monthly" else "%d %b %Y")
        fig.update_yaxes(rangemode="tozero")
        if data["Comparable days"].sum() == 0:
            st.info("No consecutive charts are available to confirm entries during this period.")
        else:
            chart(fig,"activity",260)
    with right, panel("top"):
        title("Most returns", "Tracks ranked by confirmed re-entries")
        if s.r:
            ranked(s.songs.sort_values(["reentries", "song"], ascending=[False, True]), s.covers, "reentries")
        else:
            st.caption("No returns in this selection.")
        st.button("Explore a track", icon=":material/graphic_eq:", key="go_track", width="stretch",
                  on_click=go_to, args=("Chart explorer",))
    if s.r:
        short = sum(e["gap_days"] == 1 for e in s.r)
        insight("One-day gaps", f"{short} of {len(s.r)} returns ({short/len(s.r):.1%}) followed just one day outside the chart. "
                f"Requiring two or more days out leaves {len(s.r)-short} returns.")
    with panel("latest"):
        pending = c["events"] - c["scored"]
        detail = (f"Missing scores (—) for {pending} of {c['events']} returns. Coverage ended before day 7 or a confirmed exit."
                  if pending else "Momentum uses the first seven chart days or an earlier confirmed exit.")
        title("Recent chart returns", detail)
        table(s.returns.sort_values(["entry_date", "entry_rank"], ascending=[False, True]), EVENTS, "recent", 252)
    download(data.reset_index(), "activity", "Download chart activity")


def go_to(page):
    st.session_state.nav = page


def explorer(s, labels, audit, start, end):
    ids = sorted(s.visible.track_id.unique(), key=lambda x:labels[x].casefold())
    default = s.songs.sort_values("reentries", ascending=False).iloc[0].track_id if s.r else ids[0]
    tid = st.selectbox("Track to explore", ids, index=ids.index(default), format_func=labels.get, key="explore_song")
    d = s.visible[s.visible.track_id == tid].sort_values("date")
    history = s.starts[s.starts.track_id == tid].copy()
    r = history[history.kind=="reentry"]
    metrics(("Chart days",len(d),"Within the date range"), ("Peak position",f"#{d.position.min()}","Best observed rank"),
            ("Returns",len(r),"Confirmed in this range"), ("Median time out",fmt(r.gap_days.median(), ".1f"," d"),"Before a return"))
    with panel("timeline"):
        title("Chart journey", "Gaps separate chart runs. Amber bands mark dates without a reliable chart.")
        measure = st.segmented_control("Measure", ["Rank","Popularity"], default="Rank", required=True, key="measure",
                                       label_visibility="collapsed")
        field = "position" if measure == "Rank" else "popularity"
        x, y = [], []
        for _, run in d.groupby("event_id", sort=False):
            x.extend([*run.date, None])
            y.extend([*run[field], None])
        fig = go.Figure(go.Scatter(x=x, y=y, mode="lines+markers", line_color=PURPLE, marker_size=4,
                                   name=measure, connectgaps=False, hovertemplate="%{x|%d %b %Y} · %{y}<extra></extra>"))
        for kind, color in [("reentry",TEAL),("first_observed",GOLD),("history_gap",PINK),("boundary","#9096ad")]:
            m = d[(d.kind==kind)&(d.observed_day==1)]
            if not m.empty:
                fig.add_scatter(x=m.date,y=m[field],mode="markers",marker=dict(color=color, size=10,symbol="diamond"),
                                name=KINDS[kind],hovertemplate="%{x|%d %b %Y} · %{y}<extra></extra>")
        for day in audit["calendar"]:
            if day["status"]!="usable" and start <= date.fromisoformat(day["date"]) <= end:
                when = pd.Timestamp(day["date"])
                fig.add_vrect(x0=when-pd.Timedelta(hours=12), x1=when+pd.Timedelta(hours=12),
                              line_width=1, line_color=GOLD, fillcolor=GOLD, opacity=.38)
        if field=="position":
            fig.update_yaxes(range=[51,0],tickvals=[1,10,20,30,40,50],tickprefix="#")
        fig.update_xaxes(type="date",nticks=8)
        chart(fig,"journey",355,hovermode="closest",dragmode="zoom")
        download(d, "history", "Download daily positions")
    with panel("history"):
        title("Entry and exit dates", "An exit is the first complete chart without this track. Blank exits indicate incomplete follow-up.")
        history["type"] = history.kind.map(KINDS)
        table(history, {"type":"Run type","entry_date":"Entry","exit_date":"Exit","gap_days":"Days out",
                        "observed_days":"Days seen","peak_rank":"Peak","momentum":"Momentum"},"journeys")


def comebacks(s):
    gap = st.segmented_control("Minimum days off the chart", [1, 2, 7],
                               format_func=lambda n: "All returns" if n == 1 else f"{n}+ days",
                               default=1, required=True, key="gap_limit")
    r = s.returns[s.returns.gap_days >= gap]
    if r.empty:
        st.info("No returns followed an absence this long. Choose a shorter gap.")
        return
    counts = s.songs if gap == 1 else pd.DataFrame(leaderboard(records(r)))
    metrics(("Returns", len(r), f"Of {len(s.returns)} selected returns"), ("Repeat tracks", int((counts.reentries>=2).sum()), "At least two returns"),
            ("Median gap",fmt(r.gap_days.median(),".1f"," d"),"Off the chart"),
            ("Mean rank jump",fmt(r.rank_jump.mean(),"+.1f"),"Versus last rank before exit"))
    if gap > 1:
        subset = describe(records(r))
        day7 = fmt(subset["retained_day7"], ".1%")
        base = fmt(s.rc["retained_day7"], ".1%")
        insight(f"After {gap}+ days out", f"Day 7 retention is {day7} versus {base} for all selected returns. "
                f"The comparison includes {subset['tracks']} tracks with longer gaps.")
    with panel("scatter"):
        title("Time away vs. comeback strength", "Each dot is a scored return. Hover for the track and date.")
        fig = go.Figure()
        for label,color in zip(["single","album","compilation"], COLORS):
            v = r[(r.album_type==label)&r.momentum.notna()]
            if not v.empty:
                fig.add_scatter(x=v.gap_days,y=v.momentum,mode="markers", name=label.title(),
                                marker=dict(color=color,opacity=.69,size=9),
                                customdata=v[["song","artist","entry_date"]].astype(str).values,
                                hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>%{x} days out · %{y:.1f} momentum<extra></extra>")
        fig.update_xaxes(title="Days outside the chart · log scale",type="log",tickvals=[1,2,3,5,7,10,14,30,60,90,180])
        fig.update_yaxes(title="Momentum score",range=[-3,103])
        if fig.data:
            chart(fig,"timeaway",335,hovermode="closest")
        else:
            st.caption("No fully observed scoring windows.")
    with panel("returns"):
        title("Return log", "Positive jumps indicate improvement. Full event details are included in the CSV.")
        table(r.sort_values("momentum",ascending=False),{**EVENTS,"rank_jump":"Rank jump","pop_jump":"Pop. change"},"return_log")
    with panel("frequency"):
        title("Re-entry frequency")
        table(counts.sort_values("reentries",ascending=False),{"song":"Song","artist":"Artist","reentries":"Returns",
              "multi_day_gap_returns":"2+ days out","median_gap":"Median gap","mean_momentum":"Avg. momentum"},"frequency")


def momentum(s):
    if not s.r and not s.f:
        st.info("No new runs in this range. Widen the dates to compare momentum.")
        return
    metrics(("Return momentum",fmt(s.rc["mean_momentum"]),"Average score out of 100"),
            ("First observation",fmt(s.fc["mean_momentum"]),"Average score out of 100"),
            ("Recovery speed",fmt(s.rc["mean_recovery"],".2f"),"Places per day after return"),
            ("Unfinished runs",s.rc["censored"],"Returns at a coverage boundary"))
    with panel("retention"):
        title("How long do tracks stay?", "Estimated probability of still charting on each day. Day one is the entry date.")
        span = st.segmented_control("Follow-up",["14 days","30 days","Full run"], default="30 days",
                                    required=True, key="span",label_visibility="collapsed")
        fig = go.Figure()
        tables = []
        for label, curve in s.curves():
            tables.append(curve.assign(group=label))
            v = curve if span=="Full run" else curve.head(int(span.split()[0]))
            trace = line(v.day, v.retained, label, PURPLE if label=="Re-entry" else TEAL, step=True)
            trace.update(customdata=v.at_risk,hovertemplate="%{y:.1%} · %{customdata} at risk<extra></extra>")
            fig.add_trace(trace)
        fig.update_yaxes(range=[0,1.03],tickformat=".0%")
        fig.update_xaxes(title="Day of run",tickprefix="Day ")
        chart(fig,"retention",310)
        download(pd.concat(tables),"survival","Download retention curves")
    with panel("spikes"):
        title("Momentum spikes", "Each point is a scored run. Open a track in Chart explorer for daily ranks.")
        fig = go.Figure()
        for frame, label, color in [(s.first,"First observation",TEAL),(s.returns,"Re-entry",PURPLE)]:
            v = frame.dropna(subset=["momentum"])
            if not v.empty:
                fig.add_scatter(x=v.entry_date, y=v.momentum,name=label,mode="markers",
                                marker=dict(size=8,opacity=.72,color=color),text=v.song+" · "+v.artist,
                                hovertemplate="%{text}<br>%{x|%d %b %Y} · %{y:.1f}<extra></extra>")
        if fig.data:
            fig.update_yaxes(range=[-3,103],title="Momentum")
            chart(fig,"spikes",300,hovermode="closest")
        else:
            st.caption("The scoring windows are still incomplete.")
    with panel("decay"):
        title("Rank stability after entry","Decay measures places lost per day after the peak. Lower rank variability indicates steadier positions.")
        runs = pd.concat([s.first,s.returns]).sort_values("momentum",ascending=False).copy()
        runs["type"] = runs.kind.map(KINDS)
        table(runs,{"type":"Run type","song":"Track","artist":"Artist","momentum":"Score","recovery_speed":"Speed",
                    "post_peak_decay":"Decay","rank_sd":"Rank SD","mean_absolute_rank_change":"Daily movement"},"stability")


def content(s):
    variants = [s.index, album_index(s.r, by_track=True), album_index([e for e in s.r if e["gap_days"]>=2])]
    metrics(("Album index",fmt(variants[0],".2f"),"Singles = 100"),
            ("Equal track weight",fmt(variants[1],".2f"),"Within each release type"),
            ("Longer gaps",fmt(variants[2],".2f"),"Two or more days out"),
            ("Scored returns",s.rc["scored"],f"Of {len(s.r)} selected returns"))
    if None in variants:
        st.caption("An index requires scored returns in both groups and a nonzero singles average.")
    elif min(variants)<100<max(variants):
        insight("Release strategy", "The apparent winner changes with the counting method. These results alone do not justify favoring one release format.")
    with panel("attributes"):
        title("Momentum by content attribute", "Release details are taken from each return date. The same track may appear in multiple groups.")
        attribute = st.selectbox("Compare by", ["Release type","Album size","Duration","Explicit content"], key="attr")
        df = s.returns.copy()
        if attribute == "Release type":
            df["group"] = df.album_type.str.title()
        elif attribute == "Album size":
            df["group"] = pd.cut(df.total_tracks,[0,1,6,float("inf")],labels=["1 track","2–6 tracks","7+ tracks"])
        elif attribute == "Duration":
            df["group"] = pd.cut(df.duration_min,[0,3,4,float("inf")],right=False,labels=["Under 3 min","3 to <4 min","4+ min"])
        else:
            df["group"] = df.is_explicit.map({True:"Explicit",False:"Clean"})
        summary = pd.DataFrame([dict(group=key,**describe(records(g))) for key,g in df.groupby("group",observed=True)])
        fig = go.Figure()
        for i,(name,g) in enumerate(df.groupby("group",observed=True)):
            if g.momentum.notna().any():
                fig.add_box(y=g.momentum.dropna(),name=str(name),marker_color=COLORS[i],boxmean=True, boxpoints="outliers")
        if fig.data:
            fig.update_yaxes(title="Momentum / 100",range=[-3,103])
            chart(fig,"box",286,hovermode="closest",showlegend=False)
            st.caption("The box spans the middle 50% of scores. The solid line is the median and the dotted line is the mean.")
        table(summary,{"group":"Group","events":"Returns","tracks":"Tracks","scored":"Scored","mean_momentum":"Avg. score",
                       "mean_recovery":"Places/day","median_retention":"Median days"},"groups")
    with panel("length"):
        title("Track length and return strength", "Each point represents one scored comeback.")
        v = df.dropna(subset=["momentum"])
        if not v.empty:
            fig = go.Figure(go.Scatter(x=v.duration_min,y=v.momentum,mode="markers",text=v.song+" · "+v.artist,
                            marker=dict(color=v.total_tracks,colorscale=[TEAL,PURPLE],size=8,opacity=.73,showscale=True,
                                        colorbar=dict(title="Tracks",thickness=10)),customdata=v.total_tracks,
                            hovertemplate="%{text}<br>%{x:.2f} min · %{customdata} tracks<br>Score %{y:.1f}<extra></extra>"))
            fig.update_xaxes(title="Duration in minutes")
            fig.update_yaxes(title="Momentum")
            chart(fig,"length",300,hovermode="closest")
        download(df,"content","Download content data")



def fandom(s):
    with panel("leaders"):
        title("Track leaderboard", "Proxy score out of 100. The main ranking requires at least three scored returns.")
        all_tracks = st.toggle("Include tracks with one or two scored returns", key="limited")
        leaders = s.songs[s.songs.scored_returns >= (1 if all_tracks else 3)].copy()
        if leaders.empty:
            st.info("No eligible tracks. Include limited evidence or widen the filters.")
        else:
            left,right = st.columns([1.15,1])
            with left:
                ranked(leaders,s.covers,"fandom_proxy",1)
            with right:
                index = {x.track_id:f"{x.song} · {x.artist}" for x in leaders.itertuples()}
                tid = st.selectbox("Score breakdown",list(index),format_func=index.get,key="breakdown")
                t = leaders[leaders.track_id==tid].iloc[0]
                scores = [40*t.frequency_component,20*t.pop_component,20*t.speed_component,20*t.retention_component]
                fig = go.Figure(go.Bar(y=["Frequency","Pop. rise","Recovery","Retention"],
                                       x=scores,marker_color=COLORS,orientation="h",text=[f"{v:.1f}" for v in scores],
                                       textposition="outside",textfont_color="#f2f1ff",hovertemplate="%{x:.2f} points<extra></extra>"))
                fig.update_xaxes(range=[0,46],visible=False)
                fig.update_yaxes(autorange="reversed")
                chart(fig,"proxy",195,hovermode="closest")
            table(leaders,{"song":"Song","artist":"Artist","fandom_proxy":"Proxy","reentries":"Returns",
                           "scored_returns":"Scored","multi_day_gap_returns":"2+ days out","evidence":"Evidence"},"proxy_ranking",235)
    insight("Interpret with care", "The score combines return frequency, popularity rises, recovery speed and retention. Repeated chart movement cannot establish coordinated streaming or measure fan counts.")
    with panel("versus"):
        title("Artist comparison", "Choose two artist credits among the selected returns.")
        choices = s.returns.artist.value_counts().index.tolist()
        if len(choices)<2:
            st.caption("Select at least two artist credits with returns to compare them.")
        else:
            left,right = st.columns(2)
            one = left.selectbox("Artist A",choices,key="artist1")
            two = right.selectbox("Artist B",[x for x in choices if x!=one],key="artist2")
            duo = pd.DataFrame([dict(artist=x,**describe(records(s.returns[s.returns.artist==x]))) for x in [one,two]])
            table(duo,{"artist":"Artist","events":"Returns","tracks":"Tracks","scored":"Scored","mean_momentum":"Avg. score",
                       "mean_recovery":"Places/day","median_retention":"Median days"},"artists")


def quality(audit):
    metrics(("Raw positions",f"{audit['rows']:,}","Original input"),
            ("Usable positions",f"{audit['usable_rows']:,}","Complete charts only"),
            ("Coverage",f"{audit['usable_days']} / {audit['calendar_days']}","Usable calendar days"),
            ("Segments",audit["segments"],"Continuous observation periods"))
    documents = [("Research paper", "PULSE-Research-Paper.pdf"),
                 ("Executive summary", "PULSE-Executive-Summary.pdf")]
    folder = ROOT / "output" / "pdf"
    if all((folder / file).is_file() for _, file in documents):
        with panel("documents"):
            title("Research and policy", "Full study and two-page briefing for government stakeholders")
            for column, (label, file) in zip(st.columns(2), documents):
                column.download_button(label + " (PDF)", (folder / file).read_bytes(),
                                       file_name=file, mime="application/pdf", on_click="ignore",
                                       icon=":material/download:", width="stretch")
    cal = pd.DataFrame(audit["calendar"])
    with panel("issues"):
        title("Dates held out","Neither a missing chart nor a conflicting chart establishes a track’s exit.")
        table(cal[cal.status!="usable"],{"date":"Date","status":"Reason","rows":"Rows","distinct_tracks":"Tracks",
                                        "distinct_positions":"Ranks"},"calendar",export=cal)
        st.caption("The calendar download contains all dates and continuity flags. Dashboard filters do not change the source audit.")
    with st.expander("How the six KPIs are calculated",expanded=True):
        st.markdown((ROOT/"METHODS.md").read_text(encoding="utf8").split("## Six KPIs")[1].split("## Files")[0])
    with st.expander("Source audit and reliability checks"):
        st.markdown((ROOT/"reports/audit.md").read_text(encoding="utf8").split("[Daily coverage")[0].replace("[audit.json](audit.json)", "the audit JSON"))
        st.code(audit["sha256"], language=None)
    st.download_button("Download methodology",(ROOT/"METHODS.md").read_bytes(),file_name="PULSE-methods.md",mime="text/markdown")
