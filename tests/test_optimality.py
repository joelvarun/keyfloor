"""Proof obligations for the solver.

The point of keyfloor is that its answer is optimal, so the tests check
optimality directly rather than checking fixed expected output: brute force on
small menus, an independent solver on every corpus menu, and the structural
invariants an access key assignment must satisfy.
"""

import itertools
import random

import pytest

from keyfloor import baseline
from keyfloor.corpus import load
from keyfloor.model import MAX_TIER, candidates, strip_marker, tier_of
from keyfloor.solve import assign, miss_penalty


def brute_force_cost(labels):
    """Exhaustive best cost, for menus small enough to enumerate."""
    texts = [strip_marker(t) for t in labels]
    cands = [candidates(t) for t in texts]
    chars = sorted(set().union(*cands)) if cands else []
    miss = miss_penalty(len(texts)) * MAX_TIER
    best = None
    options = [[None] + [c for c in chars if c in cand] for cand in cands]
    for combo in itertools.product(*options):
        used = [c for c in combo if c is not None]
        if len(set(used)) != len(used):
            continue
        total = sum(cands[i][c] if c is not None else miss
                    for i, c in enumerate(combo))
        if best is None or total < best:
            best = total
    return best


SMALL = [
    ["New", "Open", "Options", "Print", "Properties", "Paste", "Exit"],
    ["Save", "Save As", "Send", "Settings"],
    ["Cut", "Copy", "Clear", "Close"],
    ["A", "A", "A"],
    ["Zoom in", "Zoom out"],
    ["aa", "ab", "ac", "ad"],
    ["Undo", "Redo"],
]


@pytest.mark.parametrize("labels", SMALL)
def test_matches_brute_force(labels):
    assert assign(labels).cost == brute_force_cost(labels)


def test_random_menus_match_brute_force():
    rng = random.Random(20261223)
    words = ["Open", "Close", "Copy", "Cut", "Paste", "Print", "Props",
             "Save", "Send", "Stop", "Start", "Sort", "Sync", "Exit"]
    for _ in range(60):
        labels = [rng.choice(words) for _ in range(rng.randint(2, 5))]
        assert assign(labels).cost == brute_force_cost(labels)


def test_keys_are_unique_and_present():
    for group in load():
        result = assign(group.labels)
        keys = [k for k in result.keys if k is not None]
        assert len(keys) == len(set(keys)), group
        for label, key, tier in zip(group.labels, result.keys, result.tiers):
            if key is None:
                continue
            text = strip_marker(label)
            assert tier_of(text, key) == tier, (label, key)
            assert result.marked[group.labels.index(label)].count("&") >= 1


def test_dual_certifies_cost():
    """Linear programming duality: the dual bound must equal the cost."""
    for group in load():
        result = assign(group.labels)
        assert result.dual_bound == pytest.approx(result.cost), group


def test_hall_witness_is_valid():
    """Every claimed forced-unassigned count must come with a real witness."""
    for group in load():
        result = assign(group.labels)
        if not result.witness:
            assert not result.unassigned, group
            continue
        items = result.witness["items"]
        chars = set(result.witness["characters"])
        union = set()
        for text in items:
            union |= set(candidates(text))
        assert union <= chars, group
        assert len(items) - len(chars) == result.witness["forced_unassigned"]
        assert len(result.unassigned) == result.witness["forced_unassigned"]


def test_never_worse_than_baselines():
    def cost_of(labels, keys):
        texts = [strip_marker(t) for t in labels]
        miss = miss_penalty(len(texts)) * MAX_TIER
        total = 0
        for text, key in zip(texts, keys):
            tier = tier_of(text, key)
            total += miss if tier is None else tier
        return total

    for group in load():
        best = assign(group.labels).cost
        for method in (baseline.greedy, baseline.first_letter_then_scan):
            assert best <= cost_of(group.labels, method(group.labels)), group


def test_matches_scipy_reference():
    """Cross-check the in-tree Hungarian solver against scipy."""
    numpy = pytest.importorskip("numpy")
    from scipy.optimize import linear_sum_assignment

    for group in load()[:200]:
        texts = [strip_marker(t) for t in group.labels]
        cands = [candidates(t) for t in texts]
        chars = sorted(set().union(*cands))
        miss = miss_penalty(len(texts)) * MAX_TIER
        width = max(len(chars), len(texts))
        matrix = numpy.full((len(texts), width), float(miss))
        for i, cand in enumerate(cands):
            for c, tier in cand.items():
                matrix[i, chars.index(c)] = tier
        rows, cols = linear_sum_assignment(matrix)
        assert assign(group.labels).cost == pytest.approx(matrix[rows, cols].sum())
