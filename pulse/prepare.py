"""Phase 2: retain the raw input and build traceable, gap-aware daily observations."""
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
from hashlib import sha256
import json

from .audit import DAY, analyse, identity, read_source, validate


@lru_cache(maxsize=16384)
def track_id(key):
    encoded = json.dumps(key, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    return "t_" + sha256(encoded).hexdigest()[:16]


def prepare(path):
    audit = analyse(path)
    dates = {date.fromisoformat(r["date"]): r for r in audit["calendar"]}
    names, rows, rejected = defaultdict(Counter), [], []
    for record, (day, raw) in enumerate(read_source(path), 1):
        info = dates[day]
        if not info["segment"]:
            rejected.append(dict(source_record=record, reason=info["status"], **raw))
            continue
        problems = list(validate(raw))
        if problems:
            raise ValueError(f"Review record {record} before scoring: {problems}")
        key = identity(raw)
        tid = track_id(key)
        names[tid][raw["song"], raw["artist"]] += 1
        row = dict(raw, source_record=record, date=day, segment=info["segment"],
                   track_id=tid, song_key=key[0], artist_key=key[1],
                   same_ranks_as_yesterday=info["same_ranks_as_yesterday"],
                   same_data_except_date=info["same_data_except_date"])
        for field in ("position", "duration_ms", "popularity", "total_tracks"):
            row[field] = int(raw[field])
        row.update(duration_min=round(row["duration_ms"] / 60000, 6),
                   is_explicit=raw["is_explicit"] == "TRUE", zero_score=row["popularity"] == 0)
        rows.append(row)
    if not rows:
        raise ValueError("No usable charts")
    if len(names) != audit["usable_pairs"] or len(rows) != audit["usable_rows"]:
        raise ValueError("Identity collision or inconsistent source coverage")
    labels = {k: v.most_common(1)[0][0] for k, v in names.items()}
    rows.sort(key=lambda r: (r["date"], r["position"]))
    prev = {}
    for row in rows:
        tid = row["track_id"]
        row["song"], row["artist"] = labels[tid]
        last = prev.get(tid)
        adjacent = last and row["date"] - last["date"] == DAY
        row["daily_rank_gain"] = last["position"] - row["position"] if adjacent else None
        row["daily_pop_change"] = row["popularity"] - last["popularity"] if adjacent else None
        row["pop_review"] = bool(row["zero_score"] or abs(row["daily_pop_change"] or 0) >= 30
                                 or (adjacent and last["zero_score"]))
        prev[tid] = row
    return rows, rejected, audit
