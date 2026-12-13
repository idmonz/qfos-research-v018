"""Portable standard-library review of Q25 hashes, control totals and release lineage."""

from pathlib import Path
import hashlib, json, csv, collections

D = Path(__file__).resolve().parent


def read(n):
    return json.loads((D / n).read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(ok, n):
    if not ok:
        raise ValueError(n)


def rows(n):
    with (D / n).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def chain(lines):
    h = "394df6162db79d680de5f640ecc350b73975d3141c68a97fe00b1bca8def7acf"
    reg = "042ce28c589b2ebc29c532ea9b885a5ac435ea2103a6c26b57412d4913612509"
    check(sha((D / "Q25_PREREGISTRATION.json").read_bytes()) == reg, "lock")
    kinds = collections.Counter()
    for seq, b in enumerate(lines, 326):
        x = json.loads(b)
        check(
            x["previous"] == h
            and x["seq"] == seq
            and x["registration"] == reg
            and x["authority"] == 0,
            "ledger",
        )
        if x["kind"] == "registered":
            check(x["result"] == read("Q25_STATISTICS.json")[x["model"]], "decision")
        kinds[x["kind"]] += 1
        h = sha(b)
    check(
        h == read("Q25_ACCOUNTING.json")["tail"]
        and kinds
        == dict(
            registered=10,
            account=43,
            fee_stress=43,
            diagnostic=18,
            implementation_stop=4,
        ),
        "tail",
    )


def core():
    a = read("Q241_ACCEPTANCE.json")
    p = read("PR7_RECEIPT.json")
    check(
        a["tip"] == "476ee632c26c3874907ba8dc324733caa2d26d9a"
        and p["parents"] == [a["base"], a["tip"]]
        and p["merged"]
        and a["tree"] == p["tree"]
        and p["tags"]["research/v0.24.1"] == a["tip"]
        and len(p["tags"]) == 8,
        "lineage",
    )
    check(p["merge"] == read("Q25_PREREGISTRATION.json")["parent"], "parent")
    chain((D / "Q25_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines())
    stats = read("Q25_STATISTICS.json")
    check(
        set(stats) == set(read("Q25_PREREGISTRATION.json")["trials"])
        and not any(x["pass"] for x in stats.values()),
        "status",
    )
    check(
        collections.Counter(x["status"] for x in stats.values())
        == dict(UNRESOLVED=7, NOT_ACCEPTED=2, BLOCKED=1),
        "decisions",
    )
    for n, count in [("ECONOMIC_RESULTS.csv", 34), ("M3_CONDITIONAL.csv", 9)]:
        data = rows(n)
        check(
            len(data) == count and len(set(x["model"] for x in data)) == count, "books"
        )
        for x in data:
            pnl = (
                float(x["price"])
                + float(x["funding"])
                + float(x["reserve_income"])
                - float(x["fee"])
            )
            check(
                abs(pnl - float(x["net_USDT"])) < 1e-7
                and abs(pnl - float(x["fee"]) - float(x["double_net"])) < 1e-7,
                x["model"],
            )
    a = read("Q25_ACCOUNTING.json")
    check(a["checked"] == 86 and a["max_error"] < 1e-7, "audit")
    m = read("M3_QUALITY.json")
    check(
        sum(x["episodes"] for x in m["days"]) == m["eligible"] == 25714
        and sum(x["unusable"] for x in m["days"]) == 494,
        "episodes",
    )
    for n, h in read("REPLAY_RECEIPT.json")["matched"].items():
        if n.startswith("internal/"):
            check(a["hashes"][Path(n).name] == h, n)
        else:
            check(sha((D / n).read_bytes()) == h, n)
    for x in read("MEMORY_APPROVED.json")["sources"]:
        b = (D / x["name"]).read_bytes()
        check(
            sha(b) == x["sha256"]
            and hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
            == x["blob"],
            "memory",
        )
    e = read("ENGINEERING_RECEIPT.json")
    check(
        e["contract"] == sha((D / "FUTURE_OBSERVATION_CONTRACT_V2.json").read_bytes())
        and e["independent_days"] == 0
        and len(e["observations"]) == 5,
        "contract",
    )
    refs = rows("REF_REVIEW.csv")
    check(
        len(refs) == 50
        and sum(x["local_ancestry"] == "REACHABLE" for x in refs) == 33
        and all(x["authorized_changes"] == "0" for x in refs),
        "refs",
    )
    check(
        all(
            x["tip_blob"] == x["source_blob"] and x["approval"] == "0"
            for x in rows("REUSE_COMPONENTS.csv")
        ),
        "metadata",
    )


def main():
    manifest = read("SHA256.json")
    for n, h in manifest.items():
        check(
            Path(n).name == n
            and "/" not in n
            and chr(92) not in n
            and sha((D / n).read_bytes()) == h,
            n,
        )
    core()
    print(
        "Q25 PASS",
        len(manifest),
        "hashes, 118 ledger records, 86 accounts, authority 0",
    )


if __name__ == "__main__":
    main()
