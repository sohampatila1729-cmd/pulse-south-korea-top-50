"""Phase 3: chart spells, exits, returns and retrospective seven-day scores."""
from collections import defaultdict
from statistics import pstdev
from .audit import DAY

WINDOW = 7


def scale(value, cap):
    return max(0, min(1, value / cap))


def spike(gain, pop_rise, peak, speed):
    return 35 * scale(gain, 10) + 25 * scale(pop_rise, 3) + 25 * (50 - peak) / 49 + 15 * scale(speed, 3)


def profile(spell, end):
    """An exit closes the window early. An observation boundary does not."""
    ranks = [r["position"] for r in spell]
    pop = [r["popularity"] for r in spell]
    n = len(spell)
    peak_day = ranks.index(min(ranks))
    tail = ranks[peak_day:]
    changes = [b - a for a, b in zip(ranks, ranks[1:])]
    closed = spell[-1]["date"] < end
    window = ranks[:WINDOW]
    peak = min(window)
    lag = window.index(peak)
    gain = window[0] - peak
    speed = gain / lag if lag else 0
    jumps = [(a, b) for a, b in zip(pop, pop[1:WINDOW])]
    valid = [b - a for a, b in jumps if a and b]
    rise = max([0] + valid)
    raw_rise = max([0] + [b - a for a, b in jumps])
    complete = closed or n >= WINDOW
    return dict(
        last_seen=spell[-1]["date"], exit_date=spell[-1]["date"] + DAY if closed else None,
        right_censored=not closed, observed_days=n, retention_days=n if closed else None,
        entry_rank=ranks[0], last_rank=ranks[-1], peak_rank=min(ranks),
        peak_date=spell[peak_day]["date"], days_to_peak=peak_day,
        rank_gain=ranks[0] - min(ranks), entry_popularity=pop[0],
        pop_rate_per_day=(pop[-1] - pop[0]) / (n - 1) if n > 1 and pop[0] and pop[-1] else None,
        post_peak_decay=(tail[-1] - tail[0]) / (len(tail) - 1) if len(tail) > 1 else None,
        rank_sd=pstdev(ranks) if n > 1 else None,
        mean_absolute_rank_change=sum(map(abs, changes)) / len(changes) if changes else None,
        peak_rank_7d=peak, gain_7d=gain, days_to_peak_7d=lag,
        recovery_speed=speed if complete else None,
        pop_pairs_7d=len(valid), pop_zero_in_window=0 in pop[:WINDOW],
        max_pop_rise_7d=rise if valid else None, window_complete=complete,
        momentum=spike(gain, rise, peak, speed) if complete else None,
        momentum_with_zeros=spike(gain, raw_rise, peak, speed) if complete else None)


def build_events(rows):
    """Group full history before interactive filters. Input must be chronological."""
    bounds, groups = {}, defaultdict(list)
    for r in rows:
        seg, day = r["segment"], r["date"]
        if seg not in bounds:
            bounds[seg] = [day, day]
        bounds[seg][1] = day
        groups[r["track_id"]].append(r)
    events = []
    for tid, history in groups.items():
        spells = []
        for r in history:
            if not spells or r["date"] - spells[-1][-1]["date"] != DAY or (
                    r["segment"] != spells[-1][-1]["segment"]):
                spells.append([])
            spells[-1].append(r)
        prior = last_return = None
        for run in spells:
            start = run[0]
            day, seg = start["date"], start["segment"]
            first, end = bounds[seg]
            if prior is None or prior["segment"] != seg:
                last_return = None
                kind = "boundary" if day == first else ("first_observed" if prior is None else "history_gap")
            else:
                kind = "reentry"
            event = {k: start[k] for k in ("track_id", "segment", "song", "artist", "album_type",
                                            "duration_min", "total_tracks", "is_explicit")}
            event.update(event_id=f"{tid}_{day}", entry_date=day, kind=kind, **profile(run, end))
            event.update(previous_exit=None, gap_days=None, rank_jump=None, pop_jump=None,
                         gap_pop_rate=None, days_since_reentry=None)
            if kind == "reentry":
                elapsed = (day - prior["date"]).days
                delta = start["popularity"] - prior["popularity"]
                event.update(previous_exit=prior["date"] + DAY, gap_days=elapsed - 1,
                             rank_jump=prior["position"] - start["position"], pop_jump=delta,
                             gap_pop_rate=delta / elapsed if start["popularity"] and prior["popularity"] else None,
                             days_since_reentry=(day - last_return).days if last_return else None)
                last_return = day
            if kind == "boundary":
                for field in ("momentum", "momentum_with_zeros", "retention_days", "recovery_speed"):
                    event[field] = None
            for index, r in enumerate(run, 1):
                r.update(event_id=event["event_id"], kind=kind, observed_day=index)
            events.append(event)
            prior = run[-1]
    return sorted(events, key=lambda e: (e["entry_date"], e["entry_rank"]))
