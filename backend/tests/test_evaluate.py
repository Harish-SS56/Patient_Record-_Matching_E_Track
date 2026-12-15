from math import isclose

from linkage.evaluate import blocking_report, error_pairs, pairwise_prf, true_pair_set


def test_perfect_clustering_scores_one():
    true = {1: "a", 2: "a", 3: "b", 4: "b", 5: "c"}
    r = pairwise_prf({k: v.upper() for k, v in true.items()}, true)
    assert r["precision"] == r["recall"] == r["f1"] == 1.0


def test_known_example():
    # truth: {1,2,3} and {4,5}; prediction merges 1,2 and 4,5,3 -> TP pairs: (1,2) and (4,5)
    true = {1: "a", 2: "a", 3: "a", 4: "b", 5: "b"}
    pred = {1: 0, 2: 0, 3: 1, 4: 1, 5: 1}
    r = pairwise_prf(pred, true)
    assert (r["tp"], r["fp"], r["fn"]) == (2, 2, 2)
    assert isclose(r["precision"], 0.5) and isclose(r["recall"], 0.5)


def test_all_singletons_has_zero_recall():
    true = {1: "a", 2: "a", 3: "b"}
    r = pairwise_prf({1: 1, 2: 2, 3: 3}, true)
    assert r["recall"] == 0.0 and r["precision"] == 1.0


def test_error_pairs_list_the_same_mistakes_the_counts_report():
    true = {1: "a", 2: "a", 3: "a", 4: "b", 5: "b"}
    pred = {1: 0, 2: 0, 3: 1, 4: 1, 5: 1}
    fp, fn = error_pairs(pred, true)
    r = pairwise_prf(pred, true)
    assert len(fp) == r["fp"] and len(fn) == r["fn"]


def test_blocking_report_recall():
    true = {1: "a", 2: "a", 3: "a", 4: "b"}
    assert true_pair_set(true) == {(1, 2), (1, 3), (2, 3)}
    rep = blocking_report({(1, 2): 1, (1, 4): 2}, true, {"B1": 1, "B2": 2})
    assert isclose(rep["recall"], 1 / 3) and rep["candidate_pairs"] == 2
