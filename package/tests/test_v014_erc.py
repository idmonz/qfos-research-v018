"""Regression for the line-search termination observed in the actual v0.10 run."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from economic_diagnostics import erc


class ErcSolverTermination(unittest.TestCase):
    covariance = np.array([
        [2.2526383359550465e-05, 4.453322491612564e-06, -2.6042727045828543e-06, -3.7617108406086667e-06],
        [4.453322491612564e-06, 1.84353080166737e-05, -2.205892001422511e-06, -4.835506339355323e-06],
        [-2.6042727045828543e-06, -2.205892001422511e-06, 9.100461566930848e-06, 2.478672041759151e-06],
        [-3.7617108406086667e-06, -4.835506339355323e-06, 2.478672041759151e-06, 1.8316833559217383e-05],
    ])
    last_iterate = np.array([0.4727678453666758, 0.5460080891134319, 0.7455067232731782, 0.5582783887447446])

    def test_actual_covariance(self):
        weight, contribution = erc(self.covariance)
        self.assertTrue((weight > 0).all())
        self.assertAlmostEqual(weight.sum(), 1)
        np.testing.assert_allclose(contribution, .25, rtol=0, atol=1e-6)

    def test_abnormal_line_search_with_certified_risk_contributions(self):
        with patch("economic_diagnostics.minimize",
                   return_value=SimpleNamespace(x=self.last_iterate, success=False)):
            weight, contribution = erc(self.covariance)
        np.testing.assert_array_equal(weight, self.last_iterate / self.last_iterate.sum())
        np.testing.assert_allclose(contribution, .25, rtol=0, atol=1e-6)

    def test_unverified_candidate_still_fails_closed(self):
        for candidate in (np.ones(4), np.array([np.nan, 1, 1, 1]), np.array([-1, 1, 1, 1])):
            with self.subTest(candidate=candidate), patch(
                    "economic_diagnostics.minimize", return_value=SimpleNamespace(x=candidate, success=False)):
                with self.assertRaisesRegex(ValueError, "ERC convergence/RC failure"):
                    erc(self.covariance)


if __name__ == "__main__":
    unittest.main()
