"""(Bonus B2) Unit tests cho PSI drift detection."""

import math
import pytest

from lab.drift import drift_level, psi


def test_psi_identical_distributions_is_zero():
    dist = {"giao_tre": 0.4, "hang_hong": 0.3, "sai_dia_chi": 0.2, "hoan_tien": 0.1, "khac": 0.0}
    assert psi(dist, dist) == pytest.approx(0.0, abs=1e-12)


def test_psi_matches_hand_calculated_value_and_is_symmetric():
    expected = {"a": 0.5, "b": 0.5}
    actual = {"a": 0.8, "b": 0.2}
    want = (0.8 - 0.5) * math.log(0.8 / 0.5) + (0.2 - 0.5) * math.log(0.2 / 0.5)
    assert psi(expected, actual) == pytest.approx(want, rel=1e-9)
    assert psi(actual, expected) == pytest.approx(want, rel=1e-9)


def test_psi_handles_missing_categories_with_eps_and_union_of_keys():
    expected = {"a": 1.0}
    actual = {"b": 1.0}
    eps = 1e-4
    want = 2 * (1.0 - eps) * math.log(1.0 / eps)
    assert psi(expected, actual, eps=eps) == pytest.approx(want, rel=1e-9)
    assert drift_level(psi(expected, actual, eps=eps)) == "drift"
