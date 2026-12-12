from sync.reconcile import decide, winner


def e(version, node="alice-pc", base=0, h=None, deleted=False):
    return {"version": version, "hash": h or f"{version}-{node}", "base_version": base, "updated_by_node": node, "deleted": deleted}


def test_duplicate_is_ignored():
    assert decide(e(2, base=1), e(2, base=1)) == "ignore"


def test_clean_successor_applies():
    assert decide(e(2, base=1), e(3, base=2)) == "apply"


def test_ancestor_is_ignored():
    assert decide(e(3, base=2), e(2, base=1)) == "ignore"


def test_same_version_different_content_ties_on_node_id():
    assert decide(e(5, "alice-pc"), e(5, "bob-laptop")) == "conflict_incoming"
    assert decide(e(5, "bob-laptop"), e(5, "alice-pc")) == "conflict_local"


def test_higher_version_wins_even_from_a_divergent_base():
    assert decide(e(4, "bob-laptop"), e(6, "alice-pc", base=3)) == "conflict_incoming"
    assert decide(e(6, "alice-pc", base=3), e(4, "bob-laptop")) == "conflict_local"


def test_same_hash_different_versions_is_not_a_conflict():
    assert decide(e(4, h="h"), e(5, base=3, h="h")) == "apply"


def test_tombstone_ties_by_node_id():
    tomb = e(5, "bob-laptop", deleted=True)
    assert decide(tomb, e(5, "alice-pc")) == "conflict_local"
    assert decide(e(5, "alice-pc"), tomb) == "conflict_incoming"


def test_winner_order():
    assert winner(e(5, "alice-pc"), e(5, "bob-laptop")) == "incoming"
    assert winner(e(6, "alice-pc"), e(5, "zoe")) == "local"
