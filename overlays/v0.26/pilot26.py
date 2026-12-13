"""Bounded Lab read-only engineering exercise. No scheduler, archive publishing or accounts."""

from pathlib import Path
import concurrent.futures as cf, sys, subprocess as sp, time, json, hashlib

D = Path(__file__).resolve().parent
L = D.parents[1] / "qfos_alpha_research_lab"
A = L / "scripts"
R = D / "internal/lab"
sys.path.insert(0, str(A))


def arch(n, b):
    (R / n).write_bytes(b)


def run(n, args):
    start = time.time_ns() // 1000000
    try:
        p = sp.run(
            [sys.executable, "-B", str(A / n), *args], capture_output=True, timeout=158
        )
        arch(n + ".log", p.stdout + p.stderr)
        return dict(start=start, end=time.time_ns() // 1000000, returncode=p.returncode)
    except sp.TimeoutExpired as e:
        arch(n + ".log", (e.stdout or b"") + (e.stderr or b""))
        return dict(start=start, timeout=True)


def venues():
    import collect_f2_cross_venue_pit as f

    states = {}
    for k, fn in [("bybit", f.collect_bybit), ("okx", f.collect_okx)]:
        sent = time.time_ns() // 1000000
        try:
            v = fn(16)
            arch(k + ".json", json.dumps(v).encode())
            states[k] = dict(sent=sent, received=time.time_ns() // 1000000, ok=True)
        except Exception as e:
            states[k] = dict(
                sent=sent, error=type(e).__name__, code=getattr(e, "code", None)
            )
    return states


def main():
    R.mkdir(exist_ok=False)
    with cf.ThreadPoolExecutor(3) as pool:
        jobs = dict(
            m3=pool.submit(
                run,
                "collect_binance_m3_v4.py",
                [
                    "--root",
                    str(R / "m3"),
                    "--duration-seconds",
                    "120",
                    "--rotate-seconds",
                    "55",
                    "--heartbeat-interval-seconds",
                    "10",
                ],
            ),
            options=pool.submit(
                run,
                "collect_deribit_options_pit.py",
                ["--out", str(R / "opt.gz"), "--greek-sample", "6"],
            ),
            f2=pool.submit(venues),
        )
        result = {k: v.result() for k, v in jobs.items()}
    result["sha256"] = {
        p.relative_to(R).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in R.rglob("*")
        if p.is_file()
    }
    arch("record.json", json.dumps(result).encode())
    print({k: v for k, v in result.items() if k != "sha256"})


if __name__ == "__main__":
    main()
