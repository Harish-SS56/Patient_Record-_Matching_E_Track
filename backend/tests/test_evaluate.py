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


def test_bootstrap_interval_contains_the_point_estimate_and_is_degenerate_when_perfect():
    from linkage.evaluate import block_bootstrap

    true = {i: i // 3 for i in range(300)}                           # 100 entities of 3 records
    perfect = block_bootstrap(dict(true), true, n_boot=100)
    assert perfect["f1"] == [1.0, 1.0]
    pred = {i: (i // 3 if i % 30 else 999 + i) for i in range(300)}  # break one record out of every tenth entity
    est = pairwise_prf(pred, true)["f1"]
    lo, hi = block_bootstrap(pred, true, n_boot=300)["f1"]
    assert lo <= est <= hi and hi - lo > 0
