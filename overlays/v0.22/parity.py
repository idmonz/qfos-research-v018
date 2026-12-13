from boot import *
from account import run, risk


def main():
    cfg = load("PARITY_PREREG.json")
    data, w, o, fc, s, t, ts = dataset()
    from independent_v11 import interval_replay

    sys.path.insert(0, str(V / "prototype"))
    from q21_audit import actual_clock_risk
    from c12_portfolio import stats

    fn = "daily_10bp_lag1.npz"
    with gzip.open(P / "package/results/C7_full/10bp_lag1.json.gz") as f:
        c7 = json.load(f)["ledger"]
    A = {}
    n = len(ts) - 1
    check(
        n == 1065
        and str(ts[0].astype("datetime64[ms]"))[:10] == cfg["start"]
        and str(ts[-1].astype("datetime64[ms]"))[:10] == cfg["terminal"],
        "dates",
    )
    lock = list(
        csv.DictReader((V / "receipts/cashflow_hashes.csv").read_text().splitlines())
    )
    with (
        np.load(W / ".qfos_v020_work" / fn, allow_pickle=False) as z,
        np.load(W / ".qfos_v021_work/repro" / fn, allow_pickle=False) as rep,
    ):
        for k in ["raw", "weights", "names", "time"]:
            check(np.array_equal(z[k], rep[k]), k)
        check(np.array_equal(z["time"], ts[:-1] * 1000000), "ns")
        for k in ["EQ1", "EQ2"]:
            j = list(z["names"]).index(k)
            b = z["raw"][j]
            target = w[k][t - 1 : -2]
            check(
                digest(b.tobytes())
                == next(
                    v["raw_path_sha256"]
                    for v in lock
                    if v["case"] == cfg["case"] and v["model"] == k
                ),
                "frozen",
            )
            a = run(
                target,
                o[t:],
                fc[t:],
                s[t - 1 : -2],
                ts,
                cache=private / ("weekly_" + k),
            )
            ref = interval_replay(o, fc, w[k], t, 10, 1, s)
            check(np.array_equal(target, z["weights"][j]), "weight")
            err = np.max(abs(a[:, :9] - b[:, :9]), axis=0)
            c = np.array(c7[k])
            check(np.max(abs(c[:, :9] - a[:, :9])) < 1e-7, "C7")
            qref = target * (np.r_[10000.0, b[:-1, 0]] - b[:, 4])[:, None] / o[t:-1]
            diffq = max(
                np.max(abs(a[:, 9:17] - ref[:, 9:])), np.max(abs(a[:, 9:17] - qref))
            )
            check(
                diffq < 1e-9
                and np.max(err[[0, 2, 3, 4, 5]]) < 1e-7
                and np.max(err[[1, 6, 7]]) < 1e-11
                and err[8] < 1e-10,
                "tolerance",
            )
            actual = actual_clock_risk(target, s[t:-1])
            now = risk(target, s[t:-1])
            check(np.max(abs(actual - now)) < 1e-11, "risk")
            dr = np.vstack(
                [np.zeros(8), a[:-1, 9:17] * o[t + 1 : -1] / a[:-1, 0, None]]
            )
            prior = risk(dr, s[t:-1])
            over = int((actual > 0.06 + 1e-10).sum())
            if k == "EQ1":
                check(
                    over == 420 and abs(actual.max() - 0.07716900678628863) < 1e-11,
                    "420",
                )
            path = private / (k + ".npz")
            np.savez_compressed(
                path,
                ts=ts,
                assets=list(data),
                target=target,
                held_start=np.vstack([np.zeros(8), a[:-1, 9:17]]),
                held_end=np.vstack([a[:-1, 9:17], np.zeros(8)]),
                ledger=a,
                actual=actual,
                prior=prior,
            )
            A[k] = dict(
                n=n,
                weights_equal=True,
                max_abs_error=dict(
                    zip(
                        "nav return price funding fee terminal gross forecast turnover".split(),
                        err.tolist(),
                    )
                ),
                max_abs_qty=diffq,
                entry_over=over,
                entry_peak=actual.max(),
                before_trade_peak=prior.max(),
                before_trade_over=int(sum(prior > 0.06 + 1e-10)),
                file="internal/" + path.name,
                sha256=sha(path),
                stats=stats(a[:, :9]),
            )
            print(k, n, diffq, over, actual.max(), A[k]["stats"])
    save(
        "Q22_ACCOUNTING_PARITY.json",
        dict(
            status="PASS",
            columns="nav ret price funding entryFee terminalFee gross forecastRisk turnover q[8] opex slippage postEntryCash preTradeGross net unencumberedAt1x closingNotional",
            models=A,
            dates=[int(ts[0]), int(ts[-1])],
            preregistered=sha("PARITY_PREREG.json"),
            authority=AUTH,
            independent="C7 ledger, Q20/Q21 byte-linked path, independent_v11 quantities, execution_clock",
            new_trials=0,
        ),
    )


if __name__ == "__main__":
    main()
