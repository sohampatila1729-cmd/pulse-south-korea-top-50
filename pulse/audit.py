"""Read-only audit of daily Top 50 snapshots. Run with python -m pulse.audit."""
import argparse
import csv
import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/Atlantic_South_Korea.csv"
FIELDS = ("date", "position", "song", "artist", "popularity", "duration_ms",
          "album_type", "total_tracks", "is_explicit", "album_cover_url")
RANKS = list(range(1, 51))
DAY = timedelta(days=1)


def identity(row):
    """Keep credits, version labels, accents, punctuation and original script."""
    return tuple(" ".join(unicodedata.normalize("NFC", row[k]).casefold().split())
                 for k in ("song", "artist"))


def read_source(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"Unexpected schema. Expected {FIELDS}, got {reader.fieldnames}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong number of fields at line {reader.line_num}")
            try:
                day = datetime.strptime(row["date"], "%d-%m-%Y").date()
            except ValueError as err:
                raise ValueError(f"Invalid date at line {reader.line_num}") from err
            yield day, row


def number(value):
    try:
        return int(value)
    except ValueError:
        return None


def validate(row):
    for field, low, high in (("position", 1, 50), ("popularity", 0, 100),
                             ("total_tracks", 1, None), ("duration_ms", 1, None)):
        value = number(row[field])
        if value is None or value < low or (high is not None and value > high):
            yield field
    for field in ("song", "artist", "album_cover_url"):
        if not row[field].strip():
            yield field
    if row["is_explicit"] not in {"TRUE", "FALSE"}:
        yield "is_explicit"
    if row["album_type"] not in {"album", "single", "compilation"}:
        yield "album_type"


def ranks(rows):
    return [number(r["position"]) for r in rows]


def classify(rows):
    if not rows:
        return "missing"
    if len(rows) == 100 and ranks(rows[:50]) == ranks(rows[50:]) == RANKS:
        return "duplicate" if rows[:50] == rows[50:] else "conflict"
    if len(rows) != 50 or set(ranks(rows)) != set(RANKS):
        return "invalid_ranks"
    if len({identity(r) for r in rows}) != 50:
        return "duplicate_song"
    if any(set(validate(r)) & {"song", "artist"} for r in rows):
        return "invalid_identity"
    return "usable"


def analyse(path):
    by_date = defaultdict(list)
    tracks = defaultdict(list)
    blanks, invalid, seen = Counter(), Counter(), Counter()
    for day, row in read_source(path):
        by_date[day].append(row)
        tracks[identity(row)].append(row)
        seen[tuple(row.values())] += 1
        blanks.update(k for k, v in row.items() if not v.strip())
        invalid.update(validate(row))
    if not by_date:
        raise ValueError("The file contains a header but no chart rows.")
    start, end = min(by_date), max(by_date)
    calendar, conflicts, usable = [], {}, {}
    segments = 0
    for i in range((end - start).days + 1):
        day = start + i * DAY
        rows = by_date.get(day, [])
        status = classify(rows)
        if status == "usable":
            segments += int(day - DAY not in usable)
            usable[day] = {identity(r): r for r in rows}
        if status == "conflict":
            first, second = rows[:50], rows[50:]
            conflicts[day.isoformat()] = {
                "shared_tracks": len(set(map(identity, first)) & set(map(identity, second))),
                "same_rank": sum(identity(a) == identity(b) for a, b in zip(first, second)),
                "identical_rows": sum(a == b for a, b in zip(first, second)),
            }
        calendar.append(dict(date=day.isoformat(), rows=len(rows), status=status,
                             distinct_positions=len(set(ranks(rows)) - {None}),
                             distinct_tracks=len(set(map(identity, rows))),
                             segment=segments if status == 'usable' else '',
                             same_ranks_as_yesterday='', same_data_except_date=''))
    all_rows = [r for rows in by_date.values() for r in rows]
    def span(field):
        values = [number(r[field]) for r in all_rows if number(r[field]) is not None]
        return [min(values), max(values)] if values else [None, None]

    def score(day, key):
        return number(usable.get(day, {}).get(key, {}).get("popularity", ""))

    dips = jumps = pairs = repeated = 0
    for day, chart in usable.items():
        previous = usable.get(day - DAY, {})
        same_order = bool(previous) and all(
            key in previous and previous[key]["position"] == r["position"]
            for key, r in chart.items())
        repeated += int(same_order)
        entry = calendar[(day - start).days]
        entry['same_ranks_as_yesterday'] = int(same_order) if previous else ''
        entry['same_data_except_date'] = int(same_order and all(
            all(row[k] == previous[key][k] for k in FIELDS[1:])
            for key, row in chart.items())) if previous else ''
        for key in chart:
            before, now = score(day - DAY, key), score(day, key)
            if any(v is None or not 0 <= v <= 100 for v in (before, now)):
                continue
            pairs += 1
            jumps += int(abs(now - before) >= 30)
            after = score(day + DAY, key)
            dips += int(now == 0 and before > 0 and after is not None and 0 < after <= 100)

    return dict(
        file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        rows=len(all_rows), first=start.isoformat(), last=end.isoformat(),
        calendar_days=len(calendar), observed_days=len(by_date), usable_days=len(usable),
        usable_rows=50 * len(usable), segments=segments, conflicts=conflicts,
        raw_pairs=len({(r["song"], r["artist"]) for r in all_rows}),
        normalized_pairs=len(tracks), usable_pairs=len({k for chart in usable.values() for k in chart}),
        artist_credits=len({r["artist"] for r in all_rows}),
        exact_duplicate_excess=sum(n - 1 for n in seen.values()),
        blanks=dict(blanks), invalid=dict(invalid),
        ranges={k: span(k) for k in ("popularity", "duration_ms", "total_tracks")},
        album_types=dict(Counter(r["album_type"] for r in all_rows)),
        explicit=dict(Counter(r["is_explicit"] for r in all_rows)),
        varying_metadata={k: sum(len({r[k] for r in group}) > 1 for group in tracks.values())
                          for k in ("album_type", "duration_ms", "total_tracks", "is_explicit")},
        zero_scores=sum(number(r["popularity"]) == 0 for r in all_rows),
        isolated_zeros=dips, consecutive_pairs=pairs, large_changes=jumps,
        repeated_rankings=repeated, calendar=calendar,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    result = analyse(args.input)
    from .report import render
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "audit.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (args.out / "calendar.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=result["calendar"][0].keys())
        writer.writeheader()
        writer.writerows(result["calendar"])
    (args.out / "audit.md").write_text(render(result), encoding="utf-8")
    print(f"{result['rows']:,} records | {result['usable_days']} usable dates | "
          f"{result['segments']} continuous periods | {args.out}")


if __name__ == "__main__":
    main()
