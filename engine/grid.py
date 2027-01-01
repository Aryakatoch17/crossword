"""Deterministic 9x9 layout by backtracking. No model is involved here.

A partial layout is legal when every run of two or more letters is exactly one placed
word. Each new word must cross a placed one, so connectivity holds by construction.
"""
import math
import random

SIZE, WORDS = 9, 8
STEP = {"across": (0, 1), "down": (1, 0)}


def crossings(cells, word, r, c, d):
    """How many placed letters `word` would cross, or None if the spot is illegal."""
    dr, dc = STEP[d]
    n = len(word)
    if r < 0 or c < 0 or r + dr * (n - 1) >= SIZE or c + dc * (n - 1) >= SIZE:
        return None
    if (r - dr, c - dc) in cells or (r + dr * n, c + dc * n) in cells:
        return None
    hits = 0
    for i, ch in enumerate(word):
        y, x = r + dr * i, c + dc * i
        have = cells.get((y, x))
        if have is None:
            if (y + dc, x + dr) in cells or (y - dc, x - dr) in cells:
                return None
        elif have[0] != ch or have[1] != {d_ for d_ in STEP if d_ != d}:
            return None
        else:
            hits += 1
    return hits


def _place(cells, word, r, c, d):
    new = dict(cells)
    dr, dc = STEP[d]
    for i, ch in enumerate(word):
        k = (r + dr * i, c + dc * i)
        new[k] = (ch, (new[k][1] if k in new else set()) | {d})
    return new


def _clash(a, b):
    """Same story, or near-duplicate answers (ACTOR / ACTORS)."""
    x, y = a["answer"], b["answer"]
    return a["article"] == b["article"] or x in y or y in x or x[:5] == y[:5]


def _extend(cells, placed, pool, rng, budget):
    if len(placed) == WORDS:
        return placed
    budget[0] -= 1
    if budget[0] < 0:
        return None
    by_letter = {}
    for w in pool:
        for i, ch in enumerate(w["answer"]):
            by_letter.setdefault(ch, []).append((w, i))
    moves = []
    for (y, x), (ch, dirs) in cells.items():
        if len(dirs) == 2:
            continue
        d = "down" if "across" in dirs else "across"
        dr, dc = STEP[d]
        for w, i in by_letter.get(ch, ()):
            r, c = y - dr * i, x - dc * i
            hits = crossings(cells, w["answer"], r, c, d)
            if hits:
                moves.append((-hits + rng.random() * 1.5, len(moves), w, r, c, d))
    moves.sort(key=lambda m: m[:2])
    for _, _, w, r, c, d in moves[:12]:
        out = _extend(_place(cells, w["answer"], r, c, d), placed + [(w, r, c, d)],
                      [p for p in pool if p is not w and not _clash(p, w)], rng, budget)
        if out or budget[0] < 0:
            return out
    return None


def _sample(pool, k, ease, rng):
    """k candidates; each call leans at random towards easier or harder ones, so mixes span the range."""
    lean = rng.uniform(-8, 4)
    return sorted(pool, key=lambda w: -math.log(1 - rng.random()) * math.exp(-lean * ease.get(w["answer"], 0)))[:k]


def layouts(pool, seed, count, ease=None):
    """Up to `count` distinct legal layouts, each a list of (candidate, row, col, direction).

    ease: answer -> how easy the creator currently believes it is (0 to 1).
    """
    rng = random.Random(seed)
    seen, out = set(), []
    for _ in range(count * 4):
        if len(out) >= count:
            break
        # A random subset per start keeps the search cheap and the word mixes varied.
        sub = _sample(pool, 24, ease or {}, rng)
        w, d = rng.choice(sub), rng.choice(("across", "down"))
        room = SIZE - len(w["answer"])
        along, side = rng.randint(0, room), rng.randint(0, SIZE - 1)
        r, c = (side, along) if d == "across" else (along, side)
        got = _extend(_place({}, w["answer"], r, c, d), [(w, r, c, d)],
                      [p for p in sub if p is not w and not _clash(p, w)], rng, [40])
        if got:
            key = frozenset((p[0]["answer"], *p[1:]) for p in got)
            if key not in seen:
                seen.add(key)
                out.append(got)
    return out


def render(placed):
    """-> (grid rows, [(id, candidate, row1, col1, direction)]) with standard numbering."""
    g = [["#"] * SIZE for _ in range(SIZE)]
    for w, r, c, d in placed:
        dr, dc = STEP[d]
        for i, ch in enumerate(w["answer"]):
            g[r + dr * i][c + dc * i] = ch
    number = {s: n for n, s in enumerate(sorted({(r, c) for _, r, c, _ in placed}), 1)}
    words = sorted(((number[(r, c)], d, w, r, c) for w, r, c, d in placed), key=lambda t: t[:2])
    return ["".join(row) for row in g], [(f"{n}{d[0].upper()}", w, r + 1, c + 1, d) for n, d, w, r, c in words]


def crossed_share(placed):
    """For each word, the fraction of its letters that another word also uses."""
    cells = [{(r + STEP[d][0] * i, c + STEP[d][1] * i) for i in range(len(w["answer"]))} for w, r, c, d in placed]
    return [sum(k in o for k in mine for o in cells if o is not mine) / len(mine) for mine in cells]


def crossing_masks(placed):
    """For each word, a bitmask of the words it crosses."""
    cells = [{(r + STEP[d][0] * i, c + STEP[d][1] * i) for i in range(len(w["answer"]))} for w, r, c, d in placed]
    return [sum(1 << j for j, o in enumerate(cells) if o is not mine and mine & o) for mine in cells]
