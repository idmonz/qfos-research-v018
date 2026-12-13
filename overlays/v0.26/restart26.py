"""A second bounded local Lab incarnation. Record heartbeat transitions only."""

from pilot26 import A, R
import sys, subprocess as sp


def run(name, args):
    p = sp.run(
        [sys.executable, "-B", str(A / name), *args], capture_output=True, timeout=160
    )
    (R / "restart/run.log").write_bytes(p.stdout + p.stderr)
    return dict(returncode=p.returncode)


import time, json, concurrent.futures as cf


def main():
    root = R / "restart"
    root.mkdir(exist_ok=False)
    log = []
    with cf.ThreadPoolExecutor(1) as pool:
        job = pool.submit(
            run,
            "collect_binance_m3_v4.py",
            [
                "--root",
                str(root),
                "--duration-seconds",
                "120",
                "--rotate-seconds",
                "55",
                "--heartbeat-interval-seconds",
                "5",
            ],
        )
        while not job.done():
            p = root / "heartbeat/BTCUSDT.json"
            if p.exists():
                x = json.loads(p.read_bytes())
                if not log or log[-1]["observed_at_utc"] != x["observed_at_utc"]:
                    log.append(
                        {
                            k: x[k]
                            for k in [
                                "observed_at_utc",
                                "status",
                                "first_bridge_complete",
                                "m3_qualified",
                                "depth_events_total",
                                "trade_events_total",
                                "sequence_gaps_total",
                            ]
                        }
                    )
            time.sleep(2)
        rec = job.result()
    (root / "monitor.json").write_text(json.dumps(dict(job=rec, history=log)))
    print(rec, len(log), sum(x["m3_qualified"] for x in log))


if __name__ == "__main__":
    main()
