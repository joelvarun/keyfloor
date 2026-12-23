"""Measure keyfloor against the access keys Windows actually ships.

Every menu in the corpus is re-keyed from scratch by each method and scored on
the same labels, so the comparison is like for like. The shipped assignment is
the human baseline: real localizers, real product, real review.
"""

import time

from . import baseline
from .corpus import load
from .model import MAX_TIER, candidates, existing_key, strip_marker, tier_of
from .solve import assign

METHODS = ("shipped", "greedy", "first_letter_then_scan", "keyfloor")


def score_group(labels, keys):
    """Per item outcome counts for one menu."""
    texts = [strip_marker(t) for t in labels]
    missing = non_word_initial = first_char = tier_sum = assigned = 0
    for text, key in zip(texts, keys):
        tier = tier_of(text, key)
        if key is None or tier is None:
            missing += 1
            continue
        assigned += 1
        tier_sum += tier
        if tier == 0:
            first_char += 1
        if tier >= 2:
            non_word_initial += 1
    return {
        "items": len(labels),
        "missing": missing,
        "assigned": assigned,
        "first_char": first_char,
        "non_word_initial": non_word_initial,
        "tier_sum": tier_sum,
        "collisions": len(keys) - len({k for k in keys if k is not None})
                      - sum(1 for k in keys if k is None),
    }


def keys_for(method, labels):
    if method == "shipped":
        return [existing_key(t) for t in labels]
    if method == "greedy":
        return baseline.greedy(labels)
    if method == "first_letter_then_scan":
        return baseline.first_letter_then_scan(labels)
    if method == "keyfloor":
        return assign(labels).keys
    raise ValueError(method)


def run(groups=None, methods=METHODS):
    """Score every method over the corpus and return aggregate rows."""
    groups = load() if groups is None else groups
    totals = {m: {k: 0 for k in
                  ("items", "missing", "assigned", "first_char",
                   "non_word_initial", "tier_sum", "collisions")}
              for m in methods}
    seconds = {m: 0.0 for m in methods}
    # The floor is what no assignment can avoid: Hall's theorem forces these.
    forced_unassigned = 0
    certificates = []
    for group in groups:
        best = assign(group.labels)
        if best.witness and best.witness["forced_unassigned"] > 0:
            forced_unassigned += best.witness["forced_unassigned"]
            certificates.append((group, best.witness))
        for method in methods:
            start = time.perf_counter()
            keys = keys_for(method, group.labels)
            seconds[method] += time.perf_counter() - start
            row = score_group(group.labels, keys)
            for k, v in row.items():
                totals[method][k] += v
    return {
        "groups": len(groups),
        "totals": totals,
        "seconds": seconds,
        "forced_unassigned": forced_unassigned,
        "certificates": certificates,
    }


def summarize(result, methods=METHODS):
    lines = []
    head = f"{'method':24s} {'items':>6s} {'no key':>7s} {'1st char':>9s} {'inner':>7s} {'mean tier':>10s} {'dup':>5s} {'ms':>7s}"
    lines.append(head)
    lines.append("-" * len(head))
    for m in methods:
        t = result["totals"][m]
        mean_tier = t["tier_sum"] / t["assigned"] if t["assigned"] else 0.0
        lines.append(f"{m:24s} {t['items']:6d} {t['missing']:7d} "
                     f"{t['first_char']:9d} {t['non_word_initial']:7d} "
                     f"{mean_tier:10.4f} {t['collisions']:5d} "
                     f"{result['seconds'][m] * 1000:7.1f}")
    lines.append("")
    lines.append(f"groups: {result['groups']}   "
                 f"items no assignment can key (Hall floor): {result['forced_unassigned']}")
    return "\n".join(lines)
