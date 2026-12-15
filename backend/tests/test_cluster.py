from linkage.cluster import cluster_records


def groups(res):
    return sorted(sorted(g) for g in res.groups().values())


def test_pairs_above_threshold_are_joined_and_isolated_records_stay_alone():
    res = cluster_records([1, 2, 3, 4], [(1, 2, 0.95), (3, 4, 0.2)], 0.5)
    assert groups(res) == [[1, 2], [3], [4]]


def test_bridge_record_does_not_chain_two_different_people():
    """A-B and B-C score high, A-C scores low: transitive closure would merge all three. UPGMA must not."""
    scores = {(1, 2): 0.95, (2, 3): 0.9, (1, 3): 0.02}
    res = cluster_records([1, 2, 3], [(a, b, s) for (a, b), s in scores.items() if s > 0.5], 0.5, t_merge=0.5,
                          rescore=lambda pairs: [scores.get(p, 0.0) for p in pairs])
    assert len(groups(res)) == 2
    assert res.split_components


def test_clique_stays_together():
    ids = [1, 2, 3, 4]
    edges = [(a, b, 0.9) for a in ids for b in ids if a < b]
    assert groups(cluster_records(ids, edges, 0.5, t_merge=0.5)) == [[1, 2, 3, 4]]


def test_cannot_link_blocks_a_merge_even_with_a_high_score():
    res = cluster_records([1, 2, 3], [(1, 2, 0.99), (2, 3, 0.99), (1, 3, 0.99)], 0.5, t_merge=0.5,
                          cannot_link=[(1, 3)])
    g = groups(res)
    assert not any({1, 3} <= set(x) for x in g)


def test_must_link_forces_a_merge_without_any_model_score():
    assert groups(cluster_records([1, 2], [], 0.5, must_link=[(1, 2)])) == [[1, 2]]


def test_every_record_gets_exactly_one_label():
    ids = list(range(20))
    edges = [(i, i + 1, 0.9) for i in range(0, 19, 2)]
    res = cluster_records(ids, edges, 0.5)
    assert set(res.labels) == set(ids)
