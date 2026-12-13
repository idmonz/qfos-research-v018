"""Portable Python 3.10+ review; does not fetch prices."""

from pathlib import Path
import hashlib, json, csv

D = Path(__file__).resolve().parent


def read(n):
    return json.loads((D / n).read_bytes())


def hash26(b):
    return hashlib.sha256(b).hexdigest()


def rows(n):
    with (D / n).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def check(ok, n):
    if not ok:
        raise ValueError(n)


def chain(data):
    h = "1c59eeecd33cf50f04a42ebfaec9fd68a45b3b121cb3c6da5ffdb06e19651dcd"
    reg = hash26((D / "REG26.json").read_bytes())
    check(
        reg == "ddae5e20d09930f4b47f48172fae727d7701436920fe4810e5d04d0fcdb90180",
        "registration",
    )
    for i, b in enumerate(data, 444):
        x = json.loads(b)
        check(
            x["registration"] == reg
            and x["authority"] == 0
            and x["previous"] == h
            and i == x["seq"],
            "record",
        )
        if x["kind"] == "primary":
            check(x["result"] == read("STATS26.json")[x["model"]], "stats")
        h = hash26(b)
    check(h == read("LEDGER_END.json")["tail"] and len(data) == 106, "tail")


def verify():
    chain((D / "Q26_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines())
    check(
        hash26((D / "DESIGN.md").read_bytes()) == read("REG26.json")["policy"],
        "contract",
    )
    a = read("PR8.json")
    check(
        a["merge"] == read("REG26.json")["head"]
        and a["refs"]["refs/tags/research/v0.25"]
        == a["parents"][1]
        == read("ACCEPT25.json")["head"],
        "PR8",
    )
    s = read("STATS26.json")
    adj = 0
    for i, x in enumerate(sorted(s.values(), key=lambda y: y["p"])):
        adj = max(adj, min(1, (5 - i) * x["p"]))
        check(
            abs(adj - x["holm"]) < 1e-12 and not x["pass"] and x["failed_gates"], "Holm"
        )
    check(len(s) == 5 and len(rows("Q25_STATES.csv")) == 10, "counts")
    for n in ["Q25", "Q26", "Q25M3"]:
        r = rows(n + "_STANDALONE.csv")
        c = rows(n + "_CONTRIBUTIONS.csv")
        check(
            len(r) == {"Q25": 545, "Q26": 514, "Q25M3": 91}[n]
            and [x["UTC"] for x in r] == [x["UTC"] for x in c],
            "clocks",
        )
    check(
        len(rows("LIFECYCLE.csv")) == 40
        and all(x["decision"] == "KEEP" for x in rows("LIFECYCLE.csv")),
        "permissions",
    )
    for row in rows("RESULTS.csv"):
        check(
            abs(
                sum(float(row[k]) for k in ["price", "funding"])
                - float(row["fee"])
                - float(row["net_USDT"])
            )
            < 1e-7,
            row["model"],
        )
    for item in read("MEMORY_APPROVED.json")["sources"]:
        data = (D / item["name"]).read_bytes()
        check(
            hash26(data) == item["sha256"]
            and hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest()
            == item["blob"],
            "memory",
        )
    for n, h in read("REPLAY.json")["identical"].items():
        if not n.startswith("internal/"):
            check(hash26((D / n).read_bytes()) == h, n)
    check(
        read("AUDIT26.json")["max_terminal_error"] < 1e-7
        and read("PILOT.json")["economic_days"] == 0,
        "audit",
    )


def main():
    hashes = read("SHA256.json")
    for n, h in hashes.items():
        check(
            Path(n).name == n
            and "/" not in n
            and chr(92) not in n
            and hash26((D / n).read_bytes()) == h,
            n,
        )
    verify()
    print("PASS Q26", len(hashes), "hashes / 106 records / 0 promotions")


if __name__ == "__main__":
    main()
