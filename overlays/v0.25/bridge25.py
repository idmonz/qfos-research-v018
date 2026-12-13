"""Descriptive decomposition only. No new arms, weights, ranking or inference."""

from base25 import np, load, table, check


def main():
    b = load("books.npz")
    rows = []

    def es(x):
        return -np.sort(x[:, 1])[: int(np.ceil(len(x) * 0.05))].mean() * 10000

    def net(x):
        return x[-1, 0] - 10000

    for eq in ("EQ1", "EQ2"):
        base = b[eq][0]
        for name in sorted(k[:-2] for k in b if k.endswith("_q")):
            ref = eq + ("_RESERVE" if name == "CASH" else "_IDLE")
            a = b[ref][0]
            combo = b[eq + "_" + name][0]
            standalone = b[name][0]
            left = net(a) - net(base)
            own = net(standalone) * (1 if name == "CASH" else 0.125)
            cross = combo[:, 8].sum()
            right = net(combo) - net(base)
            check(abs(left + own + cross - right) < 1e-7, name)
            rows.append(
                dict(
                    benchmark=eq,
                    sleeve=name,
                    counterfactual=ref,
                    resize_net=left,
                    sleeve_net=own,
                    embedded_offset=cross,
                    total_change=right,
                    delta_vs_idle=net(combo) - net(a),
                    ES05_bp_base=es(base),
                    ES05_bp_idle=es(a),
                    ES05_bp_combined=es(combo),
                    gross_base=base[:, 5].mean(),
                    gross_idle=a[:, 5].mean(),
                    gross_combined=combo[:, 5].mean(),
                    role="accounting only",
                )
            )
    table("PORTFOLIO_BRIDGE.csv", rows)


if __name__ == "__main__":
    main()
