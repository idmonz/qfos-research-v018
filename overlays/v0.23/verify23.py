from pathlib import Path
import json, hashlib, csv
from memory import audit

D = Path(__file__).resolve().parent


def check():
    m = json.loads((D / "SHA256.json").read_bytes())
    for n, h in m.items():
        p = (D / n).resolve()
        if p.parent != D or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            raise ValueError(n)
    for f, count in [
        ("Q23_PORTFOLIO_COMPARISONS.csv", 12),
        ("Q23_COST_AND_CAPITAL_EFFICIENCY.csv", 312),
        ("Q23_MATCHED_CONTROLS.csv", 12),
        ("QFOS_CROSS_REPOSITORY_CAPABILITY_MATRIX.csv", 18),
    ]:
        with (D / f).open(encoding="utf-8-sig") as fp:
            rows = list(csv.reader(fp))
            if len(rows) != count + 1 or len(set(map(len, rows))) != 1:
                raise ValueError(f)
    print("PASS", len(m), "files", audit())


if __name__ == "__main__":
    check()
