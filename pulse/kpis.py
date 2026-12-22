"""Cohort summaries, retention estimates and track-level engagement proxies."""
from collections import Counter, defaultdict
from statistics import mean, median
from .events import scale


def avg(values):
    available = [v for v in values if v is not None]
    return mean(available) if available else None


def survival(events):
    """Discrete Kaplan-Meier. An exit after n chart days first affects day n+1."""
    exits = Counter(e["observed_days"] for e in events if not e["right_censored"])
    censored = Counter(e["observed_days"] for e in events if e["right_censored"])
    risk, p, curve = len(events), 1.0, []
    for day in range(1, max((e["observed_days"] for e in events), default=0) + 1):
        next_p = p * (1 - exits[day] / risk)
        curve.append(dict(day=day, at_risk=risk, retained=p, exits=exits[day],
                          censored=censored[day], survival_after_day=next_p))
        risk -= exits[day] + censored[day]
        p = next_p
    return curve


def describe(events):
    curve = survival(events)
    def retained(day):
        if len(curve) >= day:
            return curve[day-1]["retained"]
        return 0 if curve and curve[-1]["survival_after_day"] == 0 else None
    return dict(events=len(events), tracks=len({e["track_id"] for e in events}),
                scored=sum(e["momentum"] is not None for e in events),
                censored=sum(e["right_censored"] for e in events),
                mean_momentum=avg(e["momentum"] for e in events),
                mean_recovery=avg(e["recovery_speed"] for e in events),
                median_retention=next((r["day"] for r in curve if r["survival_after_day"] <= .5), None),
                retained_day3=retained(3), retained_day7=retained(7))


def group(rows, field):
    result = defaultdict(list)
    for r in rows:
        result[r[field]].append(r)
    return result


def leaderboard(events):
    table = []
    for tid, history in group(events, "track_id").items():
        returns = [x for x in history if x["kind"] == "reentry"]
        valid = [x for x in returns if x["momentum"] is not None]
        n = len(returns)
        score = None
        freq = n / (n + 3)
        sharp = avg(scale(e["max_pop_rise_7d"] or 0, 3) for e in valid)
        speed = avg(scale(e["recovery_speed"], 3) for e in valid)
        stay = avg(min(7, e["observed_days"]) / 7 for e in valid)
        if valid:
            score = 40 * freq + 20 * (sharp + speed + stay)
        row = history[0]
        table.append(dict(track_id=tid, song=row["song"], artist=row["artist"],
                          observed_days=sum(e["observed_days"] for e in history),
                          reentries=n, multi_day_gap_returns=sum(e["gap_days"] >= 2 for e in returns),
                          scored_returns=len(valid), median_gap=median(e["gap_days"] for e in returns) if n else None,
                          mean_momentum=avg(e["momentum"] for e in valid),
                          frequency_component=freq, pop_component=sharp, speed_component=speed,
                          retention_component=stay, fandom_proxy=score,
                          evidence="repeat" if len(valid) >= 3 else ("limited" if valid else "unscored")))
    return sorted(table, key=lambda t: (-(t["fandom_proxy"] or 0), t["track_id"]))


def album_index(events, by_track=False, field="momentum"):
    values = {}
    for label in ("album", "single"):
        eligible = [e for e in events if e["album_type"] == label and e[field] is not None]
        if by_track:
            values[label] = avg(avg(e[field] for e in g) for g in group(eligible, "track_id").values())
        else:
            values[label] = avg(e[field] for e in eligible)
    if values["single"] and values["album"] is not None:
        return 100 * values["album"] / values["single"]
    return None


def summarize(events, tracks, rows):
    types = defaultdict(set)
    for r in rows:
        types[r["track_id"]].add(r["album_type"])
    returns = [e for e in events if e["kind"] == "reentry"]
    first = [e for e in events if e["kind"] == "first_observed"]
    longer = [e for e in returns if e["gap_days"] >= 2]
    cohorts = {"first_observed": first, "reentry": returns, "gap_2plus": longer}
    for label in ("single", "album", "compilation"):
        cohorts[label] = [e for e in returns if e["album_type"] == label]
    for flag, label in ((True, "explicit"), (False, "clean")):
        cohorts[label] = [e for e in returns if e["is_explicit"] == flag]
    for label, constraint in [
        ("duration_under_3", lambda e: e["duration_min"] < 3),
        ("duration_3_to_under_4", lambda e: 3 <= e["duration_min"] < 4),
        ("duration_4plus", lambda e: e["duration_min"] >= 4),
        ("tracks_1", lambda e: e["total_tracks"] == 1),
        ("tracks_2_to_6", lambda e: 2 <= e["total_tracks"] <= 6),
        ("tracks_7plus", lambda e: e["total_tracks"] >= 7)]:
        cohorts[label] = [e for e in returns if constraint(e)]
    curves = [dict(cohort=label, **row) for label, data in cohorts.items() for row in survival(data)]
    initial = {e["track_id"]: e["momentum"] for e in first if e["momentum"] is not None}
    matched = [(initial[tid], avg(e["momentum"] for e in group_rows))
               for tid, group_rows in group(returns, "track_id").items() if tid in initial]
    matched = [(x, y) for x, y in matched if y is not None]
    stats = dict(event_counts=dict(Counter(e["kind"] for e in events)),
                 tracks=len(tracks), multiple_returns=sum(t["reentries"] >= 2 for t in tracks),
                 gap_median=median(e["gap_days"] for e in returns) if returns else None,
                 matched_tracks=len(matched), matched_first=avg(x for x, y in matched),
                 matched_return=avg(y for x, y in matched),
                 album_index=album_index(returns), index_equal_tracks=album_index(returns, by_track=True),
                 index_gap_2plus=album_index(longer),
                 index_fixed_type=album_index([e for e in returns if len(types[e["track_id"]]) == 1]),
                 index_with_zeros=album_index(returns, field="momentum_with_zeros"),
                 zero_sensitive=sum(e["momentum"] != e["momentum_with_zeros"] for e in returns),
                 cohorts={k: describe(v) for k, v in cohorts.items()})
    return stats, curves
