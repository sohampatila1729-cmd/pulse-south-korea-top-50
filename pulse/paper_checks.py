"""Reproduce the manuscript's supplemental analyses from the processed tables."""
from pathlib import Path
import json
import pandas as pd
import numpy as np

from .events import build_events
from .kpis import describe, album_index, leaderboard

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"


def records(df):
    return df.astype(object).where(df.notna(), None).to_dict("records")


def identity_check():
    daily = pd.read_csv(DATA / "daily.csv", keep_default_na=False, parse_dates=["date"])
    # Merge credits only where an exact title-duration combination maps to
    # multiple primary IDs and every involved ID has one duration.
    ids = daily.groupby(["song_key", "duration_ms"]).track_id.unique()
    single_duration = daily.groupby("track_id").duration_ms.nunique()
    replacements, merged = {}, []
    for (title, duration), group in ids.items():
        if len(group) > 1 and max(single_duration[group]) == 1:
            dates = daily.loc[daily.track_id.isin(group), "date"]
            if dates.is_unique:
                merged.append(title)
                replacements.update({track:group[0] for track in group})
    daily["track_id"] = daily.track_id.replace(replacements)
    daily["date"] = daily.date.dt.date
    events = build_events(daily.to_dict("records"))
    returns = [e for e in events if e["kind"] == "reentry"]
    top = next(t for t in leaderboard(events) if t["evidence"] == "repeat")
    return dict(titles=merged, distinct=int(daily.track_id.nunique()), **describe(returns),
                album_index=album_index(returns), proxy_leader=top["song"],
                armageddon_returns=sum(e["song"]=="Armageddon" for e in returns))


def supplement():
    events = pd.read_csv(DATA / "events.csv", keep_default_na=False, na_values=[""])
    r = events[events.kind=="reentry"]
    f = events[events.kind=="first_observed"]
    paired = pd.concat([f.set_index("track_id").momentum.rename("first"),
                        r.groupby("track_id").momentum.mean().rename("return")], axis=1).dropna()
    diff = (paired["return"] - paired["first"]).to_numpy()
    # Sample whole tracks so an often-returning song is not split across replicates.
    rng = np.random.default_rng(20261222)
    changes = rng.choice(diff, (5000, len(diff)), replace=True).mean(axis=1)
    scored = r.dropna(subset=["momentum"])
    by_id = scored.groupby(["track_id","album_type"]).momentum.agg(["sum","count"]).unstack(fill_value=0)
    cols = [(s, t) for t in ["album","single"] for s in ["sum","count"]]
    values = by_id[cols].to_numpy()
    draws = rng.integers(0, len(values), (5000, len(values)))
    a, n, b, m = values[draws].sum(axis=1).T
    ratios = 100 * (a/n) / (b/m)
    by_threshold = {str(k):describe(records(r[r.gap_days>=k])) for k in [1,2,7]}
    by_rank = {}
    for tag, frame in [("first",f),("return",r)]:
        by_rank[tag] = describe(records(frame[frame.entry_rank>=41]))
    matched = dict(pairs=len(diff), mean_delta=diff.mean(), lower=int((diff<0).sum()),
                   interval=np.quantile(changes,[.025,.975]).tolist())
    return dict(matched=matched, album_scored_tracks=len(values),
                album_interval=np.quantile(ratios,[.025,.975]).tolist(),
                threshold=by_threshold, bottom_ten=by_rank, alt_identity=identity_check())


if __name__ == "__main__":
    result = supplement()
    (ROOT/"reports/paper-checks.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(json.dumps(result, indent=2))
