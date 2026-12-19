import pytest

from physics_utils import (
    calculate_educational_mu,
    cobalt_decay,
    example_pdd,
)


def test_example_pdd_is_bounded_and_continuous_at_edges():
    assert example_pdd(0) == 100
    assert example_pdd(1.5) == 100
    assert example_pdd(5) == 86
    assert example_pdd(10) == 71
    assert example_pdd(100) == 20


def test_example_pdd_rejects_negative_depth():
    with pytest.raises(ValueError):
        example_pdd(-1)
    with pytest.raises(ValueError):
        example_pdd(float("nan"))


def test_calculate_educational_mu():
    mu, pdd = calculate_educational_mu(200, 5, 1)
    assert pdd == 86
    assert mu == pytest.approx(232.5581395348837)


def test_calculate_educational_mu_rejects_bad_inputs():
    with pytest.raises(ValueError):
        calculate_educational_mu(0, 5, 1)
    with pytest.raises(ValueError):
        calculate_educational_mu(200, 5, 0)


def test_cobalt_decay_half_life():
    assert cobalt_decay(2.0, 5.27) == pytest.approx(1.0)
