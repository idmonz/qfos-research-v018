"""Read only the pinned C8 account and original components. Never export daily private tape."""

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
Q = D.parent / "v0.23"
V = D.parent / "v0.24"
W = D.parents[1]
I = D / "internal"
I.mkdir(exist_ok=True)


def ck(x, k):
    if not x:
        raise ValueError(k)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return digest(Path(p).read_bytes())


def read(p):
    return json.loads(Path(p).read_bytes())


file = D / "ROLE_SPECIFIC_VALIDATION_CONTRACT.json"
REG = sha(file)
ck(
    REG == "b296dfded0e1d918f43e0d864611503c3d3f6db338a5db8a13f6295eeddbafa1",
    "registration",
)
reg = read(file)
for path, h in reg["sources"].items():
    ck(sha(W / path) == h, path)
sys.path.insert(0, str(Q))
import experiment as e
from experiment import canon, np, publish, run

sys.path.insert(0, str(W / ".qfos_v021_work/parent/package/code"))
import c10_attribution
import economic_diagnostics
import governance_v12

shapley = c10_attribution.shapley
erc = economic_diagnostics.erc
shrink_cov = economic_diagnostics.shrink_cov
hac_factor = economic_diagnostics.hac_factor
hac = c10_attribution.hac
cscv = governance_v12.cscv
dsr = governance_v12.dsr

names = reg["names"]
families = np.array(reg["family"])


def emit(p, v):
    publish(D / p, canon(v) + b"\n")


def table(p, v):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, list(v[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(v)
    publish(D / p, out.getvalue().encode())


def sr(r):
    return r.mean(0) / r.std(0, ddof=1) * np.sqrt(365)


def save(p, **data):
    b = io.BytesIO()
    np.savez_compressed(b, **data)
    publish(I / p, b.getvalue())


def load(p):
    with np.load(I / p, allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def lines(parts, a, o, fc):
    q = parts * a[:, 19, None, None] / o[:-1, None, :]
    dx = np.diff(q, axis=0, prepend=q[:1] * 0) * o[:-1, None, :]

    def allocate(x):
        return abs(x) * (
            0.0005
            * abs(x.sum(1, keepdims=True))
            / np.maximum(1e-30, abs(x).sum(1, keepdims=True))
        )

    fee = allocate(dx)
    raw = abs(dx) * 0.0005
    close = q[-1:] * o[-1]
    fee[-1] += allocate(close)[0]
    raw[-1] += 0.0005 * abs(close[0])
    price = q * np.diff(o, axis=0)[:, None, :]
    fund = -q * fc[:, None, :]
    ret = (price + fund - fee).sum(2) / np.r_[10000, a[:-1, 0]][:, None]
    ck(
        abs(q.sum(1) - a[:, 9:17]).max() < 1e-8
        and abs(ret.sum(1) - a[:, 1]).max() < 1e-10,
        "qty and ret",
    )
    ck(abs(fee.sum((1, 2)) - a[:, 4:6].sum(1)).max() < 1e-8, "fee")
    return {
        "q": q,
        "return_net": ret,
        "price": price.sum(2),
        "funding": fund.sum(2),
        "fee": fee.sum(2),
        "virtual": raw.sum(2),
        "active": (abs(q).sum(2) > 0),
    }


def main():
    e.checkdisk()
    (data, w, op, fu, s, t, ts), raw = e.capture()
    ctx = (data, w, op, fu, s, t, ts)
    books, groups, mats = e.design(ctx, raw)
    o = op[t:]
    fc = fu[t:]
    S = mats[15:]
    z = {k: v[15:] for k, v in books.items()}
    idx = np.arange(t - 1, len(op) - 2)
    originals = {k: np.stack([dict(raw[k])[j] for j in idx]) * 7 for k in raw}
    unscaled = np.concatenate(
        [originals["EQ2"], z["L"][:, None], z["A"][:, None], originals["EQ1"][:, 1:4]],
        axis=1,
    )
    target = np.stack(
        [v * e.scales(v, S)[:, None] for v in unscaled.transpose(1, 0, 2)], 1
    )
    target[:, 7] = z["L"]
    target[:, 8] = z["A"]
    ck(np.isfinite(target).all() and target.shape == (1065, 12, 8), "panel")
    ck(
        sha(Q / "internal/books.npz")
        == read(Q / "Q23_VERIFICATION.json")["private_files"]["books.npz"],
        "parent",
    )
    tapes = {}
    day = {
        "ts": ts,
        "asset": np.array(list(data)),
        "target": target,
        "signal_cov": S,
        "opens": o,
        "fund_unit": fc,
    }
    details = {}
    with np.load(Q / "internal/books.npz") as f:
        for key in [
            "EQ1",
            "EQ2",
            "L",
            "A",
            "EQ1_ADD_L",
            "EQ2_ADD_L",
            "EQ1_REPLACE_L",
            "EQ2_REPLACE_L",
        ]:
            a = run(z[key], o, fc, S, ts)
            ck(np.array_equal(a, f[key + "_ledger"]), key)
            tapes[key] = a
            day[key] = a
            day[key + "_target"] = z[key]
            if key in ["A", "L"]:
                continue
            k = key[:3]
            part = groups[k][15:]
            if "_ADD" in key:
                part = np.concatenate([part * 7 / 8, z["L"][:, None] / 8], 1)
            if "_REPLACE" in key:
                part = originals[k].copy() / 7
                bars = np.array([v["perp"] for v in data.values()]).transpose(1, 0, 2)
                _, lr = e.strategies(
                    bars[:, :, 4],
                    np.arange(t - 16, len(op) - 2),
                    mats,
                    bars[:, 0, 0].astype("int64"),
                )
                part[:, 3] = lr[15:] / 7
                part *= e.scales(part.sum(1), S)[:, None, None]
            ck(abs(part.sum(1) - z[key]).max() < 1e-12, "component sum")
            seg = lines(part, a, o, fc)
            day.update({key + "_" + j: x for j, x in seg.items()})
            lab = names[:7].copy()
            if k == "EQ1":
                lab[1:4] = names[-3:]
            if "_ADD" in key:
                lab.append("L")
            if "_REPLACE" in key:
                lab[3] = "L"
            if key in groups:
                parent = e.attribution(groups[key][15:], a, o, fc, list(data))
                ck(abs(parent["actual_fee"] - seg["fee"].sum()) < 1e-7, "attribution")
            details[key] = {
                "labels": lab,
                "actual_fee": seg["fee"].sum(),
                "virtual_no_cross_fee": seg["virtual"].sum(),
                "by_sleeve": {
                    name: {
                        j: float(x[:, i].sum())
                        for j, x in seg.items()
                        if j in ["price", "funding", "fee", "virtual", "active"]
                    }
                    for i, name in enumerate(lab)
                },
                "annual_contributions_pp": dict(
                    zip(lab, seg["return_net"].mean(0) * 36500)
                ),
            }
    M = np.stack([run(v, o, fc, S, ts) for v in target.transpose(1, 0, 2)], 1)
    ck(
        np.array_equal(M[:, 7], tapes["L"]) and np.array_equal(M[:, 8], tapes["A"]),
        "standalone",
    )
    R = M[:, :, 1]
    day.update(
        standalone=M,
        net=R,
        active=(abs(M[:, :, 9:17]).sum(2) > 0),
        observed=np.ones_like(R, dtype=bool),
    )
    table(
        "ALPHA_RETURN_MATRIX.csv",
        [
            {
                "model": n,
                "family": families[j],
                "days": len(R),
                "active_days": int(day["active"][:, j].sum()),
                "inactive_with_cost": int(
                    ((~day["active"][:, j]) & (M[:, j, 4] > 0)).sum()
                ),
                "missing": 0,
                "return_pp": R[:, j].mean() * 36500,
                "vol_pct": R[:, j].std(ddof=1) * np.sqrt(365) * 100,
                "Sharpe": sr(R[:, j]),
                "price": M[:, j, 2].sum(),
                "funding": M[:, j, 3].sum(),
                "fee": M[:, j, 4:6].sum(),
                "final": M[-1, j, 0],
            }
            for j, n in enumerate(names)
        ],
    )
    bridges = {}
    for k in ["EQ1", "EQ2"]:
        tag = k + "_ADD_L"
        a, b = tapes[k], tapes[tag]
        nav = np.r_[10000, a[:-1, 0]]
        nb = np.r_[10000, b[:-1, 0]]
        x = lines(groups[tag][15:], b, o, fc)
        d = np.stack(
            [
                x["price"][:, 0] / nb - a[:, 2] / nav,
                x["price"][:, 1] / nb,
                b[:, 3] / nb - a[:, 3] / nav,
                a[:, 4:6].sum(1) / nav - x["virtual"].sum(1) / nb,
                (x["virtual"] - x["fee"]).sum(1) / nb,
            ],
            1,
        )
        ck(abs(d.sum(1) + a[:, 1] - b[:, 1]).max() < 1e-10, "bridge")
        values = []
        for mask in range(32):
            path = a[:, 1] + d[:, [bool(mask & (1 << i)) for i in range(5)]].sum(1)
            values.append(
                [[sr(path), path.mean() * 36500, path.std(ddof=1) * np.sqrt(365) * 100]]
            )
        phi = shapley(np.array(values))[:, 0]
        ck(abs(phi[:, 0].sum() - sr(b[:, 1]) + sr(a[:, 1])) < 1e-10, "efficiency")

        def desc(key):
            r = tapes[key]
            return {
                "Sharpe": sr(r[:, 1]),
                "gross": r[:, 6].mean(),
                "risk": r[:, 7].mean(),
                "days_at_6pct": int((r[:, 7] > 0.059999999).sum()),
                "vol_pct": r[:, 1].std(ddof=1) * np.sqrt(365) * 100,
                "net_annual_pp": r[:, 1].mean() * 36500,
                "MDD": e.metrics(r, 10000, ts, o)["MDD_pct"],
            }

        ctl = {}
        with (Q / "Q23_MATCHED_CONTROLS.csv").open() as f:
            prior = [row for row in csv.DictReader(f) if row["arm"] == tag]
        for row in prior:
            mode = row["match"]
            pair = [z[k], z[tag]]
            levels = [e.risk(y, S) if mode == "risk" else abs(y).sum(1) for y in pair]
            shared = np.minimum(*levels)
            u, v = [
                run(y * (shared / np.maximum(1e-30, j))[:, None], o, fc, S, ts)
                for y, j in zip(pair, levels)
            ]
            ck(
                abs((v[:, 1] - u[:, 1]).mean() * 36500 - float(row["delta_pp"])) < 1e-9,
                "matched",
            )
            ctl[mode] = {
                "delta_pp": float(row["delta_pp"]),
                "delta_SR": sr(v[:, 1]) - sr(u[:, 1]),
            }
        independent = (a[:, 1] * 7 + tapes["L"][:, 1]) / 8
        bridges[k] = {
            "base": desc(k),
            "added": desc(tag),
            "replace": desc(k + "_REPLACE_L"),
            "L": desc("L"),
            "corr": np.corrcoef(a[:, 1], tapes["L"][:, 1])[0, 1],
            "independent_fixed_mix_SR": sr(independent),
            "integrated_minus_mix_pp": (b[:, 1] - independent).mean() * 36500,
            "incremental_two_sleeve_cross_fee": (x["virtual"] - x["fee"]).sum(),
            "matched": ctl,
            "channels": ["Sharpe", "annual_pp", "vol_pct"],
            "shapley": dict(
                zip(
                    [
                        "base_resize_price",
                        "L_price",
                        "funding_delta",
                        "fee_before_cross_delta",
                        "two_sleeve_cross",
                    ],
                    phi.tolist(),
                )
            ),
        }
    save("ALPHA_RETURN_MATRIX.npz", **day)
    emit("INTEGRATED_SLEEVE_CONTRIBUTIONS.json", details)
    emit("L_ATTRIBUTION.json", bridges)
    print("PASS", R.shape, sha(I / "ALPHA_RETURN_MATRIX.npz"))


if __name__ == "__main__":
    main()
