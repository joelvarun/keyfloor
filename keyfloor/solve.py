"""Public solver: assign access keys to one group of sibling menu items."""

from .assign import hall_witness, hungarian, max_matching
from .model import (MAX_TIER, best_position, candidates, existing_key,
                    strip_marker, tier_of)


class Assignment:
    """Result of assigning access keys to one menu.

    keys[i] is the access key chosen for labels[i], or None if the item
    provably cannot be given one. marked[i] is the label with '&' inserted.
    """

    def __init__(self, labels, texts, keys, tiers, witness, dual_bound, cost):
        self.labels = labels
        self.texts = texts
        self.keys = keys
        self.tiers = tiers
        self.witness = witness
        self.dual_bound = dual_bound
        self.cost = cost

    @property
    def unassigned(self):
        return [i for i, k in enumerate(self.keys) if k is None]

    @property
    def marked(self):
        """Labels with '&' placed on the chosen key, built from clean text.

        Marking starts from the stripped text, never the input, so a label
        that already carried a marker is re-keyed rather than double marked.
        """
        return [mark(t, k) for t, k in zip(self.texts, self.keys)]

    def __repr__(self):
        return f"Assignment({self.marked!r})"


def mark(text, key):
    """Insert '&' before the best occurrence of key, escaping literal '&'.

    The chosen position is the one whose quality tier the solver priced, which
    is not always the first occurrence: in "Save As" the access key 'a' belongs
    on the word initial of "As", not on the second letter of "Save".
    """
    escaped = text.replace("&", "&&")
    if key is None:
        return escaped
    i = best_position(text, key)
    if i < 0:
        return escaped
    return text[:i].replace("&", "&&") + "&" + text[i:].replace("&", "&&")


# Leaving an item with no access key is worse than any quality tier, so the
# penalty exceeds the worst total tier any realistic menu could accumulate.
# This makes the single min-cost solve lexicographic: cardinality first.
def miss_penalty(n):
    return (MAX_TIER + 1) * n + 1


def assign(labels, weights=None, forbid=()):
    """Assign access keys to sibling menu items, optimally.

    labels may already carry '&' markers; they are stripped first. weights
    overrides the per-tier cost, as a sequence indexed by tier. forbid lists
    characters that may not be used, for example keys the host reserves.
    """
    texts = [strip_marker(t) for t in labels]
    n = len(texts)
    if n == 0:
        return Assignment([], [], [], [], None, 0.0, 0.0)
    banned = {c.lower() for c in forbid}
    cands = [{k: t for k, t in candidates(x).items() if k not in banned}
             for x in texts]
    chars = sorted(set().union(*cands)) if cands else []
    m = len(chars)
    index = {c: j for j, c in enumerate(chars)}
    adj = [[index[c] for c in sorted(cand)] for cand in cands]

    witness = None
    match_r = max_matching(adj, n, m)
    matched = sum(1 for u in match_r if u != -1)
    if matched < n:
        left, right = hall_witness(adj, n, m, match_r)
        witness = {
            "items": [texts[i] for i in left],
            "characters": [chars[j] for j in right],
            "forced_unassigned": len(left) - len(right),
        }

    tier_cost = list(weights) if weights else list(range(MAX_TIER + 1))
    miss = miss_penalty(n) * max(1, max(tier_cost) or 1)
    width = max(m, n)
    cost = [[float(miss)] * width for _ in range(n)]
    for i, cand in enumerate(cands):
        for c, tier in cand.items():
            cost[i][index[c]] = float(tier_cost[tier])

    columns, pot_rows, pot_cols = hungarian(cost, n, width)
    keys, tiers, total = [], [], 0.0
    for i, j in enumerate(columns):
        if j < m and cost[i][j] < miss:
            keys.append(chars[j])
            tiers.append(cands[i][chars[j]])
            total += cost[i][j]
        else:
            keys.append(None)
            tiers.append(None)
            total += miss
    dual = sum(pot_rows[1:]) + sum(pot_cols[1:])
    return Assignment(labels, texts, keys, tiers, witness, dual, total)


def audit(labels):
    """Report problems in access keys a menu already ships with."""
    texts = [strip_marker(t) for t in labels]
    keys = [existing_key(t) for t in labels]
    seen = {}
    for i, k in enumerate(keys):
        if k is not None:
            seen.setdefault(k, []).append(i)
    best = assign(labels)
    return {
        "missing": [i for i, k in enumerate(keys) if k is None],
        "duplicates": {k: v for k, v in seen.items() if len(v) > 1},
        "absent_from_label": [i for i, (t, k) in enumerate(zip(texts, keys))
                              if k is not None and tier_of(t, k) is None],
        "current_cost": sum(
            (tier_of(t, k) if tier_of(t, k) is not None else miss_penalty(len(texts)))
            for t, k in zip(texts, keys)
        ),
        "optimal_cost": best.cost,
        "optimal": best,
    }
