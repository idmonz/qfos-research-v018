from boot import *
import ast

quant = W / "quant_cross_instrument_v3"
pine = W / "referneces/tradingview indicators"
spot = W / ".worktrees/qfos3-economic-replay/data/qfos3_baselines"


def source_arm(i):
    c = load(R / "Q22_DATA_AND_STRATEGY_READINESS.json")["candidates"][i]
    return c["implementation_or_partial_component"][0]["commit"]


def specification(i):
    path = [
        "research/profit_v13/COMPARATOR_SPEC.json",
        "research/profit_v14/FROZEN_TRIAL.json",
        "research/qfos3_exposure_followup/CONTRACT.json",
    ][i]
    return json.loads(blob("quant", source_arm(i), path))


def collect():
    locked = {}
    codelock = {}

    def record(p, h=None):
        d = sha(p)
        check(h is None or h == d, str(p.name))
        locked[p.relative_to(W).as_posix()] = d

    for i in [0, 1, 2]:
        spec = specification(i)
        h = source_arm(i)
        if i == 2:
            record(
                pine / "Acceleration Shifts.ps",
                "279ceb770a9f29a5ad2e44ef17063d4717d0c5969113ed7199c2246bb481cc35",
            )
            for n in ["sources", "preregistration"]:
                f = "research/qfos3_economic_replay/" + n + ".json"
                b = blob("quant", h, f)
                codelock[h + ":" + f] = digest(b)
                if n == "sources":
                    for item in json.loads(b)["sources"]:
                        record(spot / item["key"], item["sha256"])
            for sym in spec["symbols"]:
                for cost in [15, 30]:
                    record(
                        W
                        / f".worktrees/qfos3-economic-replay/artifacts/qfos3_exposure/run02/{sym}-ACCEL_SHIFTS_PINE_DEFAULT-{cost}BP.json"
                    )
            for x in load(F / "SOURCE_TO_INTEGRATION_MAP.json")["quant"]["files"]:
                if x["unit"] == "quant123":
                    record(U / "quant123" / x["source_path"], x["sha256"])
            continue
        if i == 1:
            record(
                pine / "Volume Weighted Bands.ps", spec["Pine_selected_source_sha256"]
            )
        b = spec["source_binding"]
        for v in [*b["outputs"].values(), b["native_metadata"]]:
            record(quant / v["path"], v["sha256"])
        for k, v in spec["code_identity"].items():
            if k.startswith("artifacts"):
                record(quant / k, v)
            else:
                check(digest(blob("quant", h, k)) == v, k)
        record(quant / f"artifacts/profit_v{13 + i}/FULL_LEDGER.json")
        if not i:
            record(quant / "artifacts/profit_recovery_v12/FULL_LEDGER.json")
        paths = set(
            git("quant", "ls-tree", "-r", "--name-only", h, "src").decode().splitlines()
        )
        todo = ["src/profit_v" + str(13 + i) + ".py"]
        done = set()
        while todo:
            p = todo.pop()
            if p in done:
                continue
            done.add(p)
            b = blob("quant", h, p)
            codelock[h + ":" + p] = digest(b)
            dest = private / ("src" + str(13 + i)) / p
            put(dest, b)
            for node in ast.walk(ast.parse(b)):
                if isinstance(node, ast.ImportFrom):
                    prefix = (
                        ("/".join(p.split("/")[: -node.level]) + "/")
                        if node.level
                        else "src/"
                    )
                    mods = [prefix + (node.module or "").replace(".", "/")]
                elif isinstance(node, ast.Import):
                    mods = ["src/" + n.name.replace(".", "/") for n in node.names]
                else:
                    continue
                for m in mods:
                    for x in [m + ".py", m + "/__init__.py"]:
                        if x in paths:
                            todo.append(x)
    for p in [
        P / "package/results/C7_full/10bp_lag0.json.gz",
        W / ".qfos_v020_work/daily_10bp_lag0.npz",
    ]:
        record(
            p,
            load(P / "overlays/v0.20/receipts/private_hashes.json")[p.name]["sha256"]
            if p.suffix == ".npz"
            else digest(blob("research", q21, "package/results/C7_full/" + p.name)),
        )
    once("STRATEGY_SOURCE_LOCK.json", dict(files=locked, modules=codelock))
    print("source lock", len(locked), len(codelock))


def verify():
    for p, h in load("STRATEGY_SOURCE_LOCK.json")["files"].items():
        check(sha(W / p) == h, p)
    for k, h in load("STRATEGY_SOURCE_LOCK.json")["modules"].items():
        uid, p = k.split(":", 1)
        if p.startswith("src/"):
            check(
                sha(private / ("src13" if uid == source_arm(0) else "src14") / p) == h,
                p,
            )


if __name__ == "__main__":
    collect()
