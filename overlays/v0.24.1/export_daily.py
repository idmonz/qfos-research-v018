"""Build local-only daily return and contribution views from audited matrices."""

from matrix import D, I, ck, load, names, np, read, sha, table
from stack import keys


def export():
    m = load("ALPHA_RETURN_MATRIX.npz")
    a = load("stack.npz")
    for n, h in read(D / "INDEPENDENT_ACCOUNTING.json")["tapes"].items():
        ck(sha(I / n) == h, n)

    def dates(ts):
        return ts[:-1].astype("datetime64[ms]").astype("datetime64[D]").astype(str)

    table(
        I / "STANDALONE_RETURN_MATRIX.csv",
        [
            {"utc": day, **dict(zip(names, row))}
            for day, row in zip(dates(m["ts"]), m["net"], strict=True)
        ],
    )
    for name in ["EQ2_ADD_L", "NESTED"]:
        obj = m if name == "EQ2_ADD_L" else a
        labs = (
            read(D / "INTEGRATED_SLEEVE_CONTRIBUTIONS.json")[name]["labels"]
            if obj is m
            else names
        )
        calendar = dates(m["ts"] if obj is m else a["dates"])
        ret = obj[name + "_return_net"]
        table(
            I / (name + "_INTEGRATED_CONTRIBUTION_MATRIX.csv"),
            [
                {"utc": day, "portfolio": sum(row), **dict(zip(labs, row))}
                for day, row in zip(calendar, ret, strict=True)
            ],
        )
    wide = np.hstack([a[k + "_return_net"] for k in keys + ["NESTED"]])
    labels = [k + "__" + n for k in keys + ["NESTED"] for n in names]
    table(
        I / "INTEGRATED_SLEEVE_CONTRIBUTION_MATRIX.csv",
        [
            {"utc": day, **dict(zip(labels, row))}
            for day, row in zip(dates(a["dates"]), wide, strict=True)
        ],
    )


if __name__ == "__main__":
    export()
