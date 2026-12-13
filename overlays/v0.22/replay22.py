"""Run the frozen historical experiment in a new sibling directory, then compare digests."""

from boot import *
import tempfile


def main():
    checkdisk()
    check(
        sha("Q22_PREREGISTRATION.json")
        == "6a9637045d6daccdf773873929a10370bf97d11ef278a41f648cf36338489922",
        "register",
    )
    with tempfile.TemporaryDirectory(dir=D.parent, prefix="q22-recheck-") as name:
        dest = Path(name)
        if os.name == "nt":
            owner = subprocess.check_output(["whoami"], text=True).strip()
            subprocess.run(
                [
                    "icacls",
                    name,
                    "/inheritance:r",
                    "/grant:r",
                    owner + ":(OI)(CI)F",
                    "*S-1-5-18:(OI)(CI)F",
                ],
                check=True,
                capture_output=True,
            )
        for p in [
            *D.glob("*.py"),
            *[
                D / n
                for n in [
                    "PARITY_PREREG.json",
                    "Q22_PREREGISTRATION.json",
                    "Q22_PREREGISTRATION.sha256",
                    "Q22_SOURCE_LOCK.json",
                    "STRATEGY_SOURCE_LOCK.json",
                ]
            ],
        ]:
            shutil.copyfile(p, dest / p.name)
        cmds = [
            "preflight.py",
            "parity.py",
            "sources.py",
            "register.py",
            "native.py 0",
            "native.py 1",
            "accel.py",
            "evaluate.py",
            "audit22.py",
            "reconcile22.py",
            "test22.py",
            "ledger22.py",
        ]
        for i, cmd in enumerate(cmds):
            print(cmd, flush=True)
            checkdisk()
            result = subprocess.run(
                [sys.executable, "-B", *cmd.split()],
                cwd=dest,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            put(private / f"recheck_{i}.log", result.stdout)
            check(result.returncode == 0, cmd)
        files = [
            p.name
            for p in dest.iterdir()
            if p.is_file() and p.suffix != ".py" and p.name != "Q22_INTAKE.json"
        ] + list(load("Q22_BASELINE_LEDGER.json"))
        matched = {n: sha(dest / n) == sha(n) for n in sorted(files)}
        check(all(matched.values()), str([k for k, v in matched.items() if not v]))
        print("MATCH", len(matched), flush=True)
        save(
            "Q22_REPLAY_CHECK.json",
            dict(
                commands=cmds,
                byte_equal=matched,
                inputs_copied=[
                    "two registrations with digest",
                    "source locks",
                    "scripts",
                ],
                scope="new temporary directory and cold checkpoints, same pinned parent and inputs, independent of previous outputs. No additional economic trial.",
            ),
        )


if __name__ == "__main__":
    main()
