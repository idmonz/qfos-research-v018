"""Q24 locked C8 book. Use Q23 captures and Q22 net solver, C12B band contract."""

import csv
import hashlib
import itertools
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
Q = D.parent / "v0.23"
I = D / "internal"
I.mkdir(exist_ok=True)
W = D.parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_bytes())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


REG = sha(D / "Q24_PREREGISTRATION.json")
require(
    REG == "9e75789cdabb3b5bcc657a2691565fa10115eb58877f274dcca500d0b2d5bc67",
    "registration drift",
)
reg = read(D / "Q24_PREREGISTRATION.json")
for n, h in reg["source"].items():
    require(sha(W / n) == h, n)
sys.path.insert(0, str(Q))
import experiment as e
from experiment import canon, metrics, np, publish, risk, run, scales


def output(name, payload):
    publish(D / name, canon(payload) + b"\n")


def table(name, rows):
    import io

    b = io.StringIO(newline="")
    writer = csv.DictWriter(b, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    publish(D / name, b.getvalue().encode())


def drought(bars, indices, cov):
    r = np.vstack([np.zeros(8), np.diff(np.log(bars[:, :, 4]), axis=0)])
    qv = bars[:, :, 5]
    require((qv > 0).all(), "volume")
    surprise = np.zeros_like(qv)
    surprise[7:] = np.log(qv[7:] / qv[:-7])
    signals = []
    theta = None
    checkpoints = []
    for ix, j in enumerate(indices):
        if (int(bars[j, 0, 0]) // 86400000 + 3) % 7 == 0 or theta is None:
            beta = []
            window = r[j - 90 : j]
            for col in range(8):
                m = np.delete(window, col, axis=1).mean(1)
                flow = np.median(np.delete(surprise[j - 90 : j], col, axis=1), axis=1)
                x = np.column_stack((np.ones(90), m, abs(m), flow))
                b, _, rank, _ = np.linalg.lstsq(x, window[:, col], rcond=None)
                require(rank == 4, "singular")
                beta.append(b[-1])
            idx = np.argsort(-np.array(beta), kind="stable")
            z = np.zeros(8)
            z[idx[:2]] = 0.25
            z[idx[-2:]] = -0.25
            b = cov[ix].sum(1)
            b -= b.mean()
            require(b @ b > 1e-20, "projection")
            z -= b * (b @ z) / (b @ b)
            require(abs(z).sum() > 1e-10, "degenerate")
            theta = z / abs(z).sum()
            checkpoints.append([j, *beta])
        signals.append(theta)
    a = np.array(signals)
    return a * scales(a, cov)[:, None], np.array(checkpoints)


def rebudget(x, S):
    z = np.zeros_like(x)
    for sign in [1, -1]:
        leg = np.maximum(sign * x, 0)
        raw = np.sqrt(leg / np.sqrt(np.diagonal(S, axis1=1, axis2=2)))
        z += sign * raw * (leg.sum(1) / np.maximum(raw.sum(1), 1e-30))[:, None]
    return z * scales(z, S)[:, None]


def reflect(x, S):
    sd = np.sqrt(np.diagonal(S, axis1=1, axis2=2))

    def hhi(y):
        z = abs(y) * sd
        return (z * z).sum(1) / np.maximum(1e-24, z.sum(1) ** 2)

    best = hhi(x)
    w = x.copy()
    g = np.einsum("ijk,ik->ij", S, x)
    for i, j in itertools.combinations(range(8), 2):
        y = x.copy()
        step = -2 * (g[:, i] - g[:, j]) / (S[:, i, i] + S[:, j, j] - 2 * S[:, i, j])
        y[:, i] += step
        y[:, j] -= step
        score = hhi(y)
        m = (
            (x[:, i] * x[:, j] > 0)
            & (x[:, i] * y[:, i] > 0)
            & (x[:, j] * y[:, j] > 0)
            & (score < best - 1e-14)
        )
        w[m] = y[m]
        best[m] = score[m]
    err = [
        float(np.max(abs(f(x) - f(w))))
        for f in [lambda v: abs(v).sum(1), lambda v: v.sum(1), lambda v: risk(v, S)]
    ]
    require(max(err) < 1e-10, "joint constraint")
    return w, {
        "max_gross_net_risk_error": err,
        "changed_days": int((abs(w - x).sum(1) > 1e-10).sum()),
        "before": hhi(x).mean(),
        "after": best.mean(),
    }


def band(z, o, fc, S, ts, bp, cap, op, sl):
    # Preserve original C12B semantics and extend to OPEX, slippage and a quantity tape.
    from c12_portfolio import cap as bound
    from c12_portfolio import risk as forecast

    rate = bp / 20000
    slip = sl / 1e4
    nav = float(cap)
    q = np.zeros(8)
    rows = []
    mo = ts.astype("datetime64[ms]").astype("datetime64[M]")
    for j, w in enumerate(z):
        charge = op if j == 0 or mo[j] != mo[j - 1] else 0
        base = nav - charge
        px = o[j]
        cur = q * px / base
        keep = (w * cur > 0) & (abs(w - cur) <= 0.005)
        post = base
        for _ in range(12):
            new = np.where(keep, q, w * post / px)
            post = base - (rate + slip) * abs((new - q) * px).sum()
        new = np.where(keep, q, w * post / px)
        act = new * px / post
        if abs(act).sum() > 1 + 1e-12 or forecast(act, S[j]) > 0.06 + 1e-12:
            act = bound(act, S[j])
            post = base
            for _ in range(12):
                post = base - (rate + slip) * abs(act * post - q * px).sum()
            new = act * post / px
        tr = abs((new - q) * px).sum()
        price = new @ (o[j + 1] - px)
        fund = -new @ fc[j]
        terminal = abs(new * o[j + 1]).sum() if j == len(z) - 1 else 0.0
        end = post + price + fund - (rate + slip) * terminal
        act = new * px / post
        require(
            end > 0 and post > 0 and abs(base - post - (rate + slip) * tr) < 1e-7,
            "band cash",
        )
        rows.append(
            [
                end,
                end / nav - 1,
                price,
                fund,
                tr * rate,
                terminal * rate,
                abs(act).sum(),
                forecast(act, S[j]),
                (tr + terminal) / nav,
                *new,
                charge,
                slip * (tr + terminal),
                post,
                abs(q * px / nav).sum(),
                act.sum(),
                post - abs(new * px).sum(),
                terminal,
            ]
        )
        q = new
        nav = end
    return np.array(rows)


def assets(a, o, fc):
    q = a[:, 9:17]
    fees = abs(np.diff(q, axis=0, prepend=np.zeros((1, 8))) * o[:-1]) * 0.0005
    fees[-1] += abs(q[-1] * o[-1]) * 0.0005
    out = (q * (np.diff(o, axis=0) - fc) - fees) / np.r_[10000, a[:-1, 0]][:, None]
    require(abs(out.sum(1) - a[:, 1]).max() < 1e-10, "asset attribution")
    return out


def contribution(x):
    v = ((x - x.mean(0)) * (x.sum(1) - x.sum(1).mean())[:, None]).mean(0)
    return v / v.sum()


def concentration(v):
    a = abs(v)
    return float((a @ a) / (a.sum() ** 2))


def overlap(parts, ts, a, o, fc):
    names = [
        "trend",
        "momentum",
        "funding",
        "reversal",
        "shock",
        "mean_reversion",
        "breakout",
    ]
    qty = parts * a[:, 19, None, None] / o[:-1, None, :]
    dx = np.diff(qty, axis=0, prepend=qty[:1] * 0) * o[:-1, None, :]

    def split(q):
        return (
            abs(q)
            * (0.0005 * abs(q.sum(1)) / np.maximum(abs(q).sum(1), 1e-20))[:, None, :]
        )

    fee = split(dx)
    fee[-1] += split(qty[-1:] * o[-1])[0]
    r = (qty * (np.diff(o, axis=0) - fc)[:, None, :] - fee).sum(2) / np.r_[
        10000, a[:-1, 0]
    ][:, None]
    require(abs(r.sum(1) - a[:, 1]).max() < 1e-10, "family attribution")
    pairs = []
    for i, j in itertools.combinations(range(7), 2):
        x, y = parts[:, i], parts[:, j]
        pairs.append(
            {
                "pair": names[i] + "/" + names[j],
                "pnl_corr": np.corrcoef(r[:, i], r[:, j])[0, 1],
                "same_direction_l1": np.where(x * y > 0, np.minimum(abs(x), abs(y)), 0)
                .sum(1)
                .mean(),
                "opposing_l1": np.where(x * y < 0, np.minimum(abs(x), abs(y)), 0)
                .sum(1)
                .mean(),
            }
        )
    return {
        "pairs": pairs,
        "contribution": dict(zip(names, contribution(r))),
        "pre_gross": abs(parts).sum((1, 2)).mean(),
        "netted_gross": a[:, 6].mean(),
        "unnetted_fee_proxy": 0.0005 * (abs(dx).sum() + abs(qty[-1] * o[-1]).sum()),
        "net_fee": fee.sum(),
    }


def baseof(name):
    if name == "D":
        return "CASH"
    if name.endswith("BAND"):
        return name[:3] + "_RB"
    return name[:3]


def main():
    e.checkdisk()
    ctx, raw = e.capture()
    data, w, full_o, full_fc, s, t, ts = ctx
    from c12b_execution import band_replay

    o = full_o[t:]
    fc = full_fc[t:]
    idx = np.arange(t - 16, len(full_o) - 2)
    S = s[idx]
    bars = np.array([v["perp"] for v in data.values()], float).transpose(1, 0, 2)
    require(
        np.all(bars[:, :, 0] == bars[:, 0, 0][:, None])
        and np.all(np.diff(bars[:, 0, 0]) == 86400000),
        "sync",
    )
    dz, scores = drought(bars, idx, S)
    books = {"D": dz}
    aux = {}
    families = {}
    cache = {"ts": ts, "D_coeff": scores}
    attr = {}
    for k in ["EQ1", "EQ2"]:
        xy = w[k][idx]
        books[k] = xy
        parts = np.stack([dict(raw[k])[j] for j in idx])
        families[k] = parts * scales(parts.sum(1), S)[:, None, None]
        require(abs(families[k].sum(1) - xy).max() < 1e-12, "family parity")
        books[k + "_ADD"] = (7 * xy + dz) / 8
        books[k + "_RB"] = rebudget(xy, S)
        books[k + "_BAND"] = books[k + "_RB"]
        books[k + "_J"], aux[k] = reflect(xy[15:], S[15:])
        books[k + "_J"] = np.vstack([reflect(xy[:15], S[:15])[0], books[k + "_J"]])
    primary = []
    stress = []
    controls = []
    sandbox = {}
    signals = {}
    expected = read(Q / "Q23_VERIFICATION.json")
    require(
        sha(Q / "internal/books.npz") == expected["private_files"]["books.npz"],
        "old ledger",
    )
    for name, v in books.items():
        print(name, flush=True)
        e.checkdisk()
        z = v[15:]
        cache[name + "_target"] = z
        for cap, op, bp, delay, sl in [
            *[
                (c, m, b, 0, 0)
                for c, m, b in itertools.product(
                    [10000, 1000], [0, 5, 10], [10, 0, 20, 40]
                )
            ],
            (10000, 0, 10, 1, 0),
            (10000, 0, 10, 0, 3),
        ]:
            target, mat = (v[14:-1], S[14:-1]) if delay else (z, S[15:])
            a = (band if name.endswith("BAND") else run)(
                target, o, fc, mat, ts, bp, cap, op, sl
            )
            require(
                a[:, 7].max() <= 0.0600000001
                and a[:, 6].max() <= 1.0000000001
                and a[:, 22].min() > -1e-7,
                "caps",
            )
            met = metrics(a, cap, ts, o)
            stress.append(
                dict(
                    model=name,
                    monthly=op,
                    rt_bp=bp,
                    extra_day=delay,
                    half_spread_bp=sl / 3,
                    impact_bp=2 * sl / 3,
                    **met,
                )
            )
            if (cap, op) == (10000, 0) and (bp == 40 or bp == 10):
                r = assets(a, o, fc) if bp == 10 and not sl else None
                # Use actual net asset flows also under different friction.
                if r is None:
                    q = a[:, 9:17]
                    cost = abs(np.diff(q, axis=0, prepend=q[:1] * 0) * o[:-1])
                    cost[-1] += abs(q[-1] * o[-1])
                    r = (
                        q * (np.diff(o, axis=0) - fc) - cost * (bp / 2 + sl) * 0.0001
                    ) / np.r_[10000, a[:-1, 0]][:, None]
                    require(abs(r.sum(1) - a[:, 1]).max() < 1e-10, "stress attribution")
                sandbox[name, bp, delay, sl] = {
                    "mean_pp": a[:, 1].mean() * 36500,
                    "hhi": concentration(contribution(r)),
                    "turn": met["annual_turnover"],
                }
                if (bp, delay, sl) == (10, 0, 0):
                    cache[name + "_ledger"] = a
                    cache[name + "_asset"] = r
                    if name in ("EQ1", "EQ2"):
                        with np.load(Q / "internal/books.npz") as prev:
                            require(
                                np.array_equal(a, prev[name + "_ledger"]), "baseline"
                            )
                        attr[name] = overlap(families[name][15:], ts, a, o, fc)
                    if name.endswith("BAND"):
                        orig = np.zeros_like(full_o)
                        orig[idx] = v
                        old, stats = band_replay(orig, full_o, full_fc, s, t, bp, 1)
                        err = abs(old - a[:, :9]).max()
                        require(err < 1e-7, "C12B parity")
                        aux[name] = dict(stats, max_error=err)
                    cr = contribution(r)
                    act = a[:, 9:17] * o[:-1] / a[:, 19, None]
                    primary.append(
                        dict(
                            model=name,
                            actual_over=int(sum(risk(act, s[t:-1]) > 0.0600000001)),
                            hhi=concentration(cr),
                            **met,
                        )
                    )
                    signals[name] = dict(zip(data.keys(), cr))
        if name.endswith(("_RB", "_ADD", "_J")):
            base = books[name[:3]][15:]
            for label in ("gross", "risk"):
                x = [base, z]
                levels = [
                    abs(u).sum(1) if label == "gross" else risk(u, S[15:]) for u in x
                ]
                shared = np.minimum(*levels)
                pair = [
                    u * (shared / np.maximum(1e-30, f))[:, None]
                    for u, f in zip(x, levels)
                ]
                control, test = [run(u, o, fc, S[15:], ts) for u in pair]
                col = 6 if label == "gross" else 7
                err = abs(control[:, col] - test[:, col]).max()
                require(err < 1e-10, "matched")
                controls.append(
                    {
                        "model": name,
                        "control": name[:3],
                        "constraint": label,
                        "max_error": err,
                        "net_delta_pp": (test[:, 1] - control[:, 1]).mean() * 36500,
                        "base_final": control[-1, 0],
                        "final": test[-1, 0],
                        "base_hhi": concentration(contribution(assets(control, o, fc))),
                        "candidate_hhi": concentration(
                            contribution(assets(test, o, fc))
                        ),
                    }
                )
    output(
        "Q24_EXPOSURES.json", {"euler": signals, "overlap": attr, "diagnostics": aux}
    )
    table("Q24_PORTFOLIO_COMPARISONS.csv", primary)
    table("Q24_COST_AND_CAPITAL_EFFICIENCY.csv", stress)
    table("Q24_MATCHED.csv", controls)
    np.savez_compressed(I / "portfolio.npz", **cache)
    from stats24 import evaluate

    evaluate(cache, sandbox, primary, ts)
    print("PASS", len(primary), len(stress), len(controls))


if __name__ == "__main__":
    main()
