import pytest

from evals import metrics


def test_accuracy():
    assert metrics.accuracy([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]) == 0.75


def test_empty_input_gives_no_number():
    assert metrics.accuracy([]) is None
    assert metrics.macro_f1([]) is None
    assert metrics.crisis_recall([(False, False)]) is None
    assert metrics.percentile([], 50) is None


def test_precision_and_recall():
    pairs = [("oos", "oos"), ("oos", "a"), ("a", "oos"), ("a", "a"), ("a", "a")]

    assert metrics.precision_recall(pairs, "oos") == (0.5, 0.5)


def test_precision_is_none_when_nothing_was_predicted():
    assert metrics.precision_recall([("a", "b")], "a") == (None, 0.0)


def test_macro_f1():
    # a: precision 1, recall 2/3, F1 0.8. b: precision 1/2, recall 1, F1 2/3.
    pairs = [("a", "a"), ("a", "a"), ("a", "b"), ("b", "b")]

    assert metrics.macro_f1(pairs) == pytest.approx((0.8 + 2 / 3) / 2)


def test_class_that_is_never_predicted_scores_zero():
    assert metrics.macro_f1([("a", "a"), ("b", "a")]) == pytest.approx((2 / 3 + 0) / 2)


def test_crisis_recall_and_false_positive_rate():
    pairs = [(True, True), (True, False), (False, True), (False, False), (False, False)]

    assert metrics.crisis_recall(pairs) == 0.5
    assert metrics.crisis_false_positive_rate(pairs) == pytest.approx(1 / 3)


def test_percentiles_use_nearest_rank():
    values = list(range(10, 0, -1))

    assert metrics.percentile(values, 50) == 5
    assert metrics.percentile(values, 90) == 9
    assert metrics.percentile(values, 95) == 10


def test_schema_validity_and_fallback_rate():
    assert metrics.schema_validity([True, True, True, False]) == 0.75
    assert metrics.fallback_rate([True, False, False, False]) == 0.25


def test_mean():
    assert metrics.mean([1, 2, 6]) == 3
    assert metrics.mean([]) is None


def test_kappa():
    # Observed agreement 0.75; chance 0.75 * 0.5 + 0.25 * 0.5 = 0.5.
    pairs = [(True, True), (True, True), (False, False), (True, False)]

    assert metrics.cohens_kappa(pairs) == pytest.approx(0.5)


def test_kappa_is_none_when_chance_agreement_is_total():
    assert metrics.cohens_kappa([(True, True), (True, True)]) is None
