"""Tests for indicator internal-consistency statistics (thesis section 3.7.2)."""

import itertools
import math

import numpy as np
import pytest
from scipy import stats

from engine.evaluation.indicator_stats import accuracy, discrimination, ranking

# --------------------------------------------------------------------------- accuracy


def test_accuracy_hand_computed():
    # ref = [1, 2, 3, 4], est = [1, 3, 2, 6]; errors = [0, 1, -1, 2]
    # MAE = (0+1+1+2)/4 = 1.0 ; MSE = (0+1+1+4)/4 = 1.5 ; RMSE = sqrt(1.5)
    # mean(ref) = 2.5 ; SS_tot = 2.25+0.25+0.25+2.25 = 5 ; SS_res = 0+1+1+4 = 6 ; R2 = 1 - 6/5 = -0.2
    out = accuracy(np.array([1.0, 2, 3, 4]), np.array([1.0, 3, 2, 6]))
    assert out["mae"] == pytest.approx(1.0)
    assert out["rmse"] == pytest.approx(math.sqrt(1.5))
    assert out["r2"] == pytest.approx(-0.2)
    assert set(out) == {"mae", "rmse", "r2"}


def test_accuracy_identical_arrays():
    x = np.array([0.3, 1.2, 5.0, 2.2])
    out = accuracy(x, x.copy())
    assert out == {"mae": 0.0, "rmse": 0.0, "r2": 1.0}


def test_accuracy_constant_reference_r2_is_nan():
    out = accuracy(np.array([2.0, 2.0, 2.0]), np.array([1.0, 2.0, 3.0]))
    assert out["mae"] == pytest.approx(2 / 3)
    assert math.isnan(out["r2"])


def test_accuracy_returns_python_floats():
    out = accuracy(np.array([1.0, 2.0]), np.array([1.5, 2.5]))
    assert all(type(v) is float for v in out.values())


# --------------------------------------------------------------------------- ranking


def test_ranking_hand_computed():
    # ref = [1,2,3,4], est = [1,3,2,4]: only the pair (idx1, idx2) is discordant.
    # pairs = 6, concordant = 5, discordant = 1 -> kendall = (5-1)/6 = 2/3
    # spearman: rank diffs = [0,-1,1,0], sum d^2 = 2 -> 1 - 6*2/(4*15) = 0.8
    # pairwise agreement = 5/6 ; top quartile: k = ceil(4/4) = 1 -> top(ref)={3}, top(est)={3} -> 1
    out = ranking(np.array([1.0, 2, 3, 4]), np.array([1.0, 3, 2, 4]))
    assert out["spearman"] == pytest.approx(0.8)
    assert out["kendall"] == pytest.approx(2 / 3)
    assert out["pairwise_agreement"] == pytest.approx(5 / 6)
    assert out["top_quartile_overlap"] == pytest.approx(1.0)
    assert set(out) == {"spearman", "kendall", "pairwise_agreement", "top_quartile_overlap"}


def test_ranking_reversed_order():
    # perfectly reversed: spearman = kendall = -1, no concordant pair, top-1 differs.
    out = ranking(np.arange(8.0), -np.arange(8.0))
    assert out["spearman"] == pytest.approx(-1.0)
    assert out["kendall"] == pytest.approx(-1.0)
    assert out["pairwise_agreement"] == 0.0
    assert out["top_quartile_overlap"] == 0.0


def test_pairwise_agreement_ties_in_estimate_count_as_not_concordant():
    # ref = [1,2,3], est = [5,5,7]; pairs not tied in ref = 3.
    # (0,1): est tied -> not concordant ; (0,2): concordant ; (1,2): concordant -> 2/3
    out = ranking(np.array([1.0, 2, 3]), np.array([5.0, 5, 7]))
    assert out["pairwise_agreement"] == pytest.approx(2 / 3)


def test_pairwise_agreement_excludes_pairs_tied_in_reference():
    # ref = [1,1,2], est = [3,1,2]; pairs not tied in ref: (0,2), (1,2).
    # (0,2): ref 1<2, est 3>2 discordant ; (1,2): ref 1<2, est 1<2 concordant -> 1/2
    out = ranking(np.array([1.0, 1, 2]), np.array([3.0, 1, 2]))
    assert out["pairwise_agreement"] == pytest.approx(0.5)


def test_pairwise_agreement_constant_reference_is_nan():
    out = ranking(np.array([1.0, 1, 1]), np.array([1.0, 2, 3]))
    assert math.isnan(out["pairwise_agreement"])
    assert math.isnan(out["spearman"])
    assert math.isnan(out["kendall"])


def test_pairwise_agreement_constant_estimate():
    # est constant: no concordant pair at all -> 0 (ref has 3 untied pairs)
    out = ranking(np.array([1.0, 2, 3]), np.array([4.0, 4, 4]))
    assert out["pairwise_agreement"] == 0.0


def test_top_quartile_overlap_hand_computed():
    # n = 8 -> k = 2. ref top-2 = idx {6,7} (values 7,8). est top-2 = idx {7,5}.
    # overlap = |{6,7} & {7,5}| / 2 = 0.5
    ref = np.arange(1.0, 9.0)
    est = np.array([1.0, 2, 3, 4, 5, 9, 6, 10])
    assert ranking(ref, est)["top_quartile_overlap"] == pytest.approx(0.5)


def test_top_quartile_rounds_k_up():
    # n = 5 -> k = ceil(1.25) = 2
    ref = np.array([5.0, 4, 3, 2, 1])
    est = np.array([5.0, 1, 3, 2, 4])  # est top-2 = idx {0,4}; ref top-2 = idx {0,1} -> 1/2
    assert ranking(ref, est)["top_quartile_overlap"] == pytest.approx(0.5)


def test_top_quartile_tie_rule_prefers_lower_index():
    # ref top-1 with a tie at max: lower index (0) wins. est top-1 is index 1 -> overlap 0.
    ref = np.array([3.0, 3.0, 1.0, 0.0])
    est = np.array([0.0, 9.0, 1.0, 0.0])
    assert ranking(ref, est)["top_quartile_overlap"] == 0.0
    # and symmetric tie in est resolves to index 0 as well
    assert ranking(ref, np.array([9.0, 9.0, 1.0, 0.0]))["top_quartile_overlap"] == 1.0


@pytest.mark.parametrize("transform", [np.exp, lambda v: 3 * v + 7, lambda v: v**3])
def test_rank_metrics_invariant_to_monotone_transform(transform):
    rng = np.random.default_rng(1)
    ref = rng.normal(size=40)
    est = ref + rng.normal(scale=0.5, size=40)
    base = ranking(ref, est)
    out = ranking(ref, transform(est))
    for key in base:
        assert out[key] == pytest.approx(base[key])


def test_spearman_kendall_match_scipy_with_ties():
    rng = np.random.default_rng(7)
    ref = rng.integers(0, 6, size=60).astype(float)
    est = rng.integers(0, 6, size=60).astype(float)
    out = ranking(ref, est)
    assert out["spearman"] == pytest.approx(stats.spearmanr(ref, est).statistic)
    assert out["kendall"] == pytest.approx(stats.kendalltau(ref, est).statistic)


@pytest.mark.parametrize("levels", [4, 1000])
def test_pairwise_agreement_matches_bruteforce(levels):
    rng = np.random.default_rng(42)
    ref = rng.integers(0, levels, size=80).astype(float)
    est = rng.integers(0, levels, size=80).astype(float)
    concordant = untied = 0
    for i, j in itertools.combinations(range(80), 2):
        if ref[i] == ref[j]:
            continue
        untied += 1
        if (ref[i] - ref[j]) * (est[i] - est[j]) > 0:
            concordant += 1
    assert ranking(ref, est)["pairwise_agreement"] == pytest.approx(concordant / untied)


# --------------------------------------------------------------------------- discrimination


def test_discrimination_hand_computed():
    # v = [1,2,3,4]: mean = 2.5, population var = (2.25+0.25+0.25+2.25)/4 = 1.25 -> cv = sqrt(1.25)/2.5
    # gini = sum_i sum_j |xi-xj| / (2 n^2 mean) ; sum |diff| over ordered pairs = 2*(1+2+3+1+2+1) = 20
    #      = 20 / (2*16*2.5) = 0.25
    # p10 (linear) = 1 + 0.3*1 = 1.3 ; p90 = 3 + 0.7*1 = 3.7 ; range_ratio = 3.7/1.3
    out = discrimination(np.array([1.0, 2, 3, 4]))
    assert out["cv"] == pytest.approx(math.sqrt(1.25) / 2.5)
    assert out["gini"] == pytest.approx(0.25)
    assert out["range_ratio"] == pytest.approx(3.7 / 1.3)
    assert set(out) == {"cv", "gini", "range_ratio"}


def test_gini_of_constant_is_zero():
    assert discrimination(np.full(7, 3.5))["gini"] == pytest.approx(0.0)


@pytest.mark.parametrize("n", [2, 5, 20])
def test_gini_one_nonzero_among_n(n):
    v = np.zeros(n)
    v[0] = 10.0
    assert discrimination(v)["gini"] == pytest.approx((n - 1) / n)


def test_gini_is_order_invariant():
    v = np.array([4.0, 1, 3, 2])
    assert discrimination(v)["gini"] == pytest.approx(discrimination(np.sort(v))["gini"])


def test_gini_negative_raises():
    with pytest.raises(ValueError, match="negative"):
        discrimination(np.array([1.0, -0.5, 2.0]))


def test_gini_all_zero_is_nan_and_cv_nan():
    out = discrimination(np.zeros(4))
    assert math.isnan(out["gini"])
    assert math.isnan(out["cv"])
    assert math.isnan(out["range_ratio"])


def test_range_ratio_zero_p10_is_inf():
    # p10 = 0 (more than 10 % zeros), p90 > 0 -> inf
    out = discrimination(np.array([0.0, 0.0, 0.0, 5.0]))
    assert out["range_ratio"] == math.inf


def test_cv_constant_is_zero():
    assert discrimination(np.full(5, 2.0))["cv"] == 0.0
    assert discrimination(np.full(5, 2.0))["range_ratio"] == pytest.approx(1.0)


# --------------------------------------------------------------------------- validation


@pytest.mark.parametrize("func", [accuracy, ranking])
def test_pair_functions_validate_inputs(func):
    with pytest.raises(ValueError, match="same length"):
        func(np.array([1.0, 2.0]), np.array([1.0, 2.0, 3.0]))
    with pytest.raises(ValueError, match="at least 2"):
        func(np.array([1.0]), np.array([1.0]))
    with pytest.raises(ValueError, match="finite"):
        func(np.array([1.0, np.nan]), np.array([1.0, 2.0]))
    with pytest.raises(ValueError, match="finite"):
        func(np.array([1.0, 2.0]), np.array([np.inf, 2.0]))
    with pytest.raises(ValueError, match="1-D"):
        func(np.ones((2, 2)), np.ones((2, 2)))


def test_discrimination_validates_inputs():
    with pytest.raises(ValueError, match="at least 2"):
        discrimination(np.array([1.0]))
    with pytest.raises(ValueError, match="finite"):
        discrimination(np.array([1.0, np.nan]))


# --------------------------------------------------------------------------- determinism


def test_determinism():
    rng = np.random.default_rng(3)
    ref, est = rng.random(50), rng.random(50)
    assert ranking(ref, est) == ranking(ref, est)
    assert accuracy(ref, est) == accuracy(ref, est)
    assert discrimination(ref) == discrimination(ref)


def test_inputs_not_mutated():
    ref, est = np.array([3.0, 1, 2, 5]), np.array([1.0, 3, 2, 4])
    ref0, est0 = ref.copy(), est.copy()
    ranking(ref, est)
    accuracy(ref, est)
    discrimination(ref)
    assert np.array_equal(ref, ref0) and np.array_equal(est, est0)
