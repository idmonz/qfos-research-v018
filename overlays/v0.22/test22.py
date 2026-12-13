from boot import *
from account import Clock, InstrumentSpec, run, fill, intent, publish
from adapters import integrated_fixture, plan, hedge, convert, idle_opportunity
from decimal import Decimal as Dec
import unittest, tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

spec = InstrumentSpec(
    "X",
    "BTC",
    "LINEAR",
    "BTC",
    "USDT",
    "USDT",
    Dec(1),
    Dec(".1"),
    Dec(".001"),
    Dec(5),
    0,
    10,
    "test",
)


def fixture():
    w = np.tile([[0.25, 0], [-0.3, 0.2], [-0.1, 0.2], [0, 0]], (6, 1))
    return [
        w,
        np.arange(50).reshape(25, 2) + 100.0,
        np.ones_like(w) * 0.001,
        np.tile(np.eye(2), (24, 1, 1)),
        np.arange(25) * 86400000,
    ]


def child(src, path):
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from test22 import *;p=Path(sys.argv[1]);" + src,
            str(path),
        ],
        capture_output=True,
        check=True,
        cwd=D,
    ).stdout.strip()


class Cases(unittest.TestCase):
    def test_integrated(self):
        integrated_fixture()

    def test_authority(self):
        for a in [{}, AUTH | {"order": 1}, AUTH | {"live": False}, AUTH | {"x": 0}]:
            self.assertRaises(ValueError, intent, a, 0, 0)
        self.assertFalse(intent(AUTH, 1, 1)["dispatch"])

    def test_offline(self):
        import socket

        self.assertRaises(PermissionError, socket.getaddrinfo, "localhost", 80)

    def test_clock(self):
        c = Clock(1, 2, 3, 4, 5, 6, 7)
        c.verify("VALID", 2, "AS_RECEIVED", "AS_RECEIVED")
        for status, ttl, feed in [
            ("STALE", 3, "AS_RECEIVED"),
            ("VALID", 1, "AS_RECEIVED"),
            ("VALID", 3, "HISTORICAL_REVISED"),
            ("QUARANTINE", 3, "AS_RECEIVED"),
            ("PARTIAL", 3, "AS_RECEIVED"),
        ]:
            self.assertRaises(ValueError, c.verify, status, ttl, feed, "AS_RECEIVED")
        self.assertRaises(
            ValueError,
            replace(c, available=4).verify,
            "VALID",
            5,
            "AS_RECEIVED",
            "AS_RECEIVED",
        )

    def test_order(self):
        self.assertEqual(spec.order(Dec("-.0129"), 0, Dec(1000), 2), Dec("-.012"))
        self.assertEqual(spec.order(Dec(".002"), 0, Dec(1000), 2), 0)
        self.assertRaises(ValueError, replace(spec, tick=None).order, 1, 0, Dec(1), 1)

    def test_fills(self):
        self.assertEqual(fill(2, -3, 0.5, "UNKNOWN"), (0.5, "FROZEN"))
        self.assertEqual(fill(2, -3, 1), (-1, "RECONCILED"))

    def test_net(self):
        other = replace(spec, venue="Y")
        p = plan(
            [(1, spec, 3), (1, spec, -2), (2, spec, -3), (1, other, -3)],
            {spec: 100, other: 100},
            Dec(".001"),
        )
        self.assertEqual(len(p), 3)
        self.assertEqual(
            (p[1, spec]["before"], p[1, spec]["estimated"]), (Dec(".5"), Dec(".1"))
        )

    def test_inverse(self):
        inv = replace(spec, kind="INVERSE", settle="BTC", multiplier=Dec(100))
        self.assertEqual(inv.pnl(2, Dec(100), Dec(200)), 1)
        self.assertEqual(inv.funding(-2, Dec(50000), Dec(".0001")), Dec(".0000004"))
        self.assertEqual(spec.funding(2, Dec(50000), Dec(".0001")), -10)

    def test_transfer(self):
        w = {"A.BTC": Dec(2)}
        l = {"A.BTC": Dec(1)}
        self.assertRaises(ValueError, convert, w, l, "A.BTC", "B.USDT", 2, 100, 0, True)
        self.assertRaises(
            ValueError, convert, w, l, "A.BTC", "B.USDT", 1, 100, 0, False
        )
        z = convert(w, l, "A.BTC", "B.USDT", 1, 100, Dec(".01"), True)
        self.assertEqual(
            idle_opportunity(z, l, {"A.BTC": 100, "B.USDT": 1}, Dec(".1"), 365),
            Dec("9.9"),
        )

    def test_hedge(self):
        self.assertEqual(hedge([(1, 1), (5, 1), (7, -2)], 5), "LATE")
        self.assertEqual(hedge([(1, 1), (6, -1)], 5), "MATCHED")
        self.assertEqual(hedge([(1, 1)], 5), "ORPHAN")

    def test_cash(self):
        a = run(*fixture(), monthly=5, slip=1)
        np.testing.assert_allclose(
            np.diff(np.r_[10000, a[:, 0]]),
            a[:, 2] + a[:, 3] - a[:, 4] - a[:, 5] - a[:, 11] - a[:, 12],
            atol=1e-9,
        )
        self.assertGreater(a[-1, 4], 0)

    def test_future(self):
        args = fixture()
        x = run(*args)
        args[0][13:] = 0
        args[1][13:] *= 1.02
        np.testing.assert_array_equal(run(*args)[:12], x[:12])

    def test_missing(self):
        args = fixture()
        args[1][0] = np.nan
        self.assertRaises(ValueError, run, *args)

    def test_concurrent(self):
        with tempfile.TemporaryDirectory(dir=private) as td:
            p = Path(td) / "receipt"
            with ThreadPoolExecutor(5) as pool:
                outs = list(
                    pool.map(lambda _: child("print(publish(p,b'one'))", p), range(5))
                )
            self.assertEqual(sorted(outs), [b"NEW"] + [b"REUSED"] * 4)
            self.assertRaises(ValueError, publish, p, b"two")

    def test_restart(self):
        with tempfile.TemporaryDirectory(dir=private) as td:
            p = Path(td)
            child(
                "exec('try: run(*fixture(),cache=p,stop=2)\\nexcept InterruptedError: os._exit(0)')",
                p,
            )
            self.assertTrue((p / "state1.json").exists())
            (p / "state0.json").write_bytes(b"{")
            np.testing.assert_array_equal(run(*fixture(), cache=p), run(*fixture()))
            np.testing.assert_array_equal(
                run(*fixture(), bp=20, cache=p), run(*fixture(), bp=20)
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
