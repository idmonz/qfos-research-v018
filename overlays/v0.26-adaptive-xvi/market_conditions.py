"""One lagged historical risk proxy, descriptive only (never a market timing rule)."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median, stdev
import csv
import io
import zipfile

ZIP_SHA = "9d3ecbb1fa60667a80dc51f4dfd970984da4cef351f8fd2eb7ce3d982aa2dc48"
COLS = ("EQ1", "EQ2", "ALWAYS", "PERP_LOWIDIO", "PERP_RES_MOM",
        "ETF_EW", "GOLD_RESET", "GOLD_HOLD", "GOLD_TREND")


def study(rows):
    risk = {}
    for t in range(21, len(rows)):
        window = [float(x["EQ2"]) for x in rows[t-21:t-1]]
        risk[t] = stdev(window)
    states = ["HIGH" if risk[t] > median([risk[i] for i in range(21, t)])
              else "LOW_OR_EQUAL" for t in range(181, len(rows))]
    decision_rows = rows[181:]
    result = {}
    for label in ("HIGH", "LOW_OR_EQUAL"):
        chosen = [r for r, s in zip(decision_rows, states) if s == label]
        result[label] = {
            "rows": len(chosen),
            "contiguous_episodes": sum(
                s == label and (i == 0 or states[i-1] != label)
                for i, s in enumerate(states)
            ),
            "pnl_tape_sum": {c: round(sum(float(r[c]) for r in chosen), 8) for c in COLS},
            "pnl_tape_mean": {c: round(sum(float(r[c]) for r in chosen) / len(chosen), 8)
                              if chosen else None for c in COLS},
        }
    return result, states


def main(archive):
    raw = archive.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ZIP_SHA:
        raise ValueError("wrong XVI archive version")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = list(csv.DictReader(io.StringIO(z.read("input_tape.csv").decode())))
    if len(rows) != 514:
        raise ValueError("expected 514 labels")
    stats, state = study(rows)
    altered = rows[:350] + [r | {"EQ2": str(float(r["EQ2"]) * -10)} for r in rows[350:]]
    _, changed = study(altered)
    if state[:171] != changed[:171]:
        raise RuntimeError("future rows influenced historical regime labels")
    out = {"schema": "qfos-adaptive-conditions/v1", "authority": 0, "T0": None,
           "scope":"Consumed historical P&L labels and a core-risk proxy, not a verified macro regime or executable strategy. Adjacent episodes need not be independent.",
           "rule":"20-label EQ2 P&L stdev through t-2 versus expanding median of earlier such signals; warmup 181 labels; two groups only",
           "archive_sha256": ZIP_SHA, "groups": stats, "causality_prefix_check": True}
    print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    main(p.parse_args().archive)
