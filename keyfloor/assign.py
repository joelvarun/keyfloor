"""Exact access key assignment, with a checkable optimality certificate.

Assigning access keys inside one menu is an assignment problem: menu items on
one side, candidate characters on the other, an edge wherever a character
occurs in an item's label, weighted by how good that position is. The optimum
is reached in two lexicographic stages.

1. Cardinality. Maximize the number of items that get any key at all. When
   some items cannot be served, Hall's theorem supplies a witness set: a group
   of items whose candidate characters are collectively too few. That witness
   proves no assignment, however clever, can do better.
2. Cost. Among the maximum-cardinality assignments, minimize total quality
   tier. Linear programming duality supplies the matching lower bound.
"""

from .model import MAX_TIER, candidates, strip_marker

INF = float("inf")


def _augment(u, adj, match_r, seen):
    for v in adj[u]:
        if seen[v]:
            continue
        seen[v] = True
        if match_r[v] == -1 or _augment(match_r[v], adj, match_r, seen):
            match_r[v] = u
            return True
    return False


def max_matching(adj, n_left, n_right):
    """Maximum bipartite matching as match_r[right] = left, or -1."""
    match_r = [-1] * n_right
    for u in range(n_left):
        _augment(u, adj, match_r, [False] * n_right)
    return match_r


def hall_witness(adj, n_left, n_right, match_r):
    """A set of left vertices whose neighbourhood is strictly smaller.

    Built by Koenig's construction: walk alternating paths out of the unmatched
    items. The reachable items S and their neighbourhood N(S) satisfy
    |S| - |N(S)| = the number of items that must go unassigned.
    """
    match_l = [-1] * n_left
    for v, u in enumerate(match_r):
        if u != -1:
            match_l[u] = v
    left_seen = [False] * n_left
    right_seen = [False] * n_right
    stack = [u for u in range(n_left) if match_l[u] == -1]
    for u in stack:
        left_seen[u] = True
    while stack:
        u = stack.pop()
        for v in adj[u]:
            if right_seen[v] or v == match_l[u]:
                continue
            right_seen[v] = True
            w = match_r[v]
            if w != -1 and not left_seen[w]:
                left_seen[w] = True
                stack.append(w)
    return ([u for u in range(n_left) if left_seen[u]],
            [v for v in range(n_right) if right_seen[v]])


def hungarian(cost, n, m):
    """Min-cost assignment of n rows to m >= n columns, with dual potentials.

    Shortest augmenting path form of the Hungarian algorithm. Returns
    (assignment, potentials_rows, potentials_cols); the duals certify the cost.
    """
    assert n <= m
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [INF] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = INF
            j1 = -1
            for j in range(1, m + 1):
                if used[j]:
                    continue
                cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < minv[j]:
                    minv[j] = cur
                    way[j] = j0
                if minv[j] < delta:
                    delta = minv[j]
                    j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    assignment = [-1] * n
    for j in range(1, m + 1):
        if p[j]:
            assignment[p[j] - 1] = j - 1
    return assignment, u, v
