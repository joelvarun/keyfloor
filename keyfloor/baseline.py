"""Baselines that access keys are assigned with today.

These exist to be beaten honestly. Both are faithful to real practice rather
than deliberately weak: the greedy walk is what hand assignment and the
auto-mnemonic helpers in GUI toolkits do, and it already prefers good
positions. It loses only because it commits to each item before seeing what
later items need.
"""

from .model import candidates, strip_marker


def greedy(labels):
    """Walk the menu in order, taking the best still-free character each time.

    This is the natural way to do the job by hand: start at the top, give each
    item the nicest key still available. It is optimal for the item in front of
    you and can strand the items behind it.
    """
    used = set()
    keys = []
    for label in labels:
        cand = candidates(strip_marker(label))
        choice = None
        for ch, tier in sorted(cand.items(), key=lambda kv: (kv[1], kv[0])):
            if ch not in used:
                choice = ch
                break
        if choice is not None:
            used.add(choice)
        keys.append(choice)
    return keys


def first_letter_then_scan(labels):
    """Two pass variant: hand out first letters, then fill the rest.

    Several toolkits do this because it keeps the common case stable. It
    protects first characters but is even more order dependent afterwards.
    """
    texts = [strip_marker(t) for t in labels]
    keys = [None] * len(texts)
    used = set()
    for i, text in enumerate(texts):
        cand = candidates(text)
        for ch, tier in cand.items():
            if tier == 0 and ch not in used:
                keys[i] = ch
                used.add(ch)
                break
    for i, text in enumerate(texts):
        if keys[i] is not None:
            continue
        for ch, tier in sorted(candidates(text).items(), key=lambda kv: (kv[1], kv[0])):
            if ch not in used:
                keys[i] = ch
                used.add(ch)
                break
    return keys
