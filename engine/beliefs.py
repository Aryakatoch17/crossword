"""What the creator believes about who solves what. Learned only from recorded plays.

A ridge logistic regression over features the creator can see before publishing:
  access   headline  the source headline contains the answer
           article   only the article body does, and this persona reads that topic in full
           hidden    only the article body does, and this persona sees just the headline
  fame     how widely the answer is known: 3 everyone, 2 followers of that field, 1 only this story
  level    how the clue is pitched, 1 to 4 (see creator.LEVEL_TEXT)
  known    share of the answer's letters already in the grid when the reader tried it
  persona  which reader it is (absorbs habits such as giving up early)

Each persona/word pair gives one observation, its last attempt. Words never reached because the
reader gave up say nothing about the word, so they are left out; `simulate` models giving up.

An untrained creator starts from "an average word has a 0.69 chance, so eight words land on 5.5",
plus a weak hunch (PRIOR) that clues and words meant to be harder are harder. How hard anything
really is, and for whom, comes from plays. Ridge holds weights near the start until plays justify a move.
"""
import math
import random

START = 0.69
ACCESS = ("headline", "article", "hidden")
LEVELS = (1, 2, 3, 4)
FAME = (1, 2, 3)
PRIOR = {"L1": 0.5, "L2": 0.2, "L3": -0.2, "L4": -0.5, "fame3": 0.5, "fame1": -0.5}
DECAY = 0.85     # older rounds count less: the creator's clue style has moved since
RIDGE, RIDGE_PAIR, RIDGE_PERSONA = 0.3, 0.9, 1.5
BIAS = math.log(START / (1 - START))


def access(persona_topic, cand):
    if cand["in_headline"]:
        return "headline"
    return "article" if cand["topic"] == persona_topic else "hidden"


def features(persona, acc, fame, level, known):
    kind = f"fame{fame}"
    return {"bias": 1.0, acc: 1.0, kind: 1.0, f"L{level}": 1.0, "known": known * 3,
            f"{acc}*{kind}": 1.0, f"{acc}*L{level}": 1.0, persona: 1.0}


def _penalty(f):
    return RIDGE_PAIR if "*" in f else RIDGE_PERSONA if f.endswith("_fan") else RIDGE


class Beliefs:
    def __init__(self, history=()):
        """history: observations {round, persona, access, fame, level, known, solved}."""
        last = max((o["round"] for o in history), default=0)
        self.n, rows, w = {}, [], {}
        for o in history:
            x = features(o["persona"], o["access"], o["fame"], o["level"], o["known"])
            weight = DECAY ** (last - o["round"])
            rows.append((x, o["solved"], weight))
            w.update({f: PRIOR.get(f, 0.0) for f in x})
            cell = (o["access"], o["fame"], o["level"])
            self.n[cell] = self.n.get(cell, 0) + weight
        # Cyclic Newton steps: convex, deterministic, and quick at a few hundred rows.
        by_f = {f: [(i, x[f]) for i, (x, _, _) in enumerate(rows) if f in x] for f in w}
        z = [BIAS + sum(w[f] * v for f, v in x.items()) for x, _, _ in rows]
        for _ in range(60):
            moved = 0.0
            for f, hits in by_f.items():
                g, h = -_penalty(f) * (w[f] - PRIOR.get(f, 0.0)), _penalty(f)
                for i, v in hits:
                    p = 1 / (1 + math.exp(-z[i]))
                    g += rows[i][2] * (rows[i][1] - p) * v
                    h += rows[i][2] * 0.25 * v * v  # upper bound on curvature, so a step never overshoots
                step = g / h
                w[f] += step
                moved = max(moved, abs(step))
                for i, v in hits:
                    z[i] += step * v
            if moved < 1e-4:
                break
        self.w, self._memo = w, {}

    def solve(self, *key):
        """Chance that a persona solves a word: (persona, access, fame, level, share of letters known)."""
        if key not in self._memo:
            s = BIAS + sum(self.w.get(f, PRIOR.get(f, 0.0)) * v for f, v in features(*key).items())
            self._memo[key] = 1 / (1 + math.exp(-s))
        return self._memo[key]

    def table(self):
        """Solve chance per access, kind and level with a fifth of the letters known, persona aside."""
        return {f"{a}, fame {n}, level {l}": round(self.solve("", a, n, l, 0.2), 2)
                for a in ACCESS for n in FAME for l in LEVELS}


# ---------- forecasting a whole game ----------

GAMES = 120
_rng = random.Random(0)
LUCK = [[_rng.random() for _ in range(8)] for _ in range(GAMES)]  # the same luck for every plan, so plans compare fairly


def simulate(beliefs, persona, limit, words, crossing):
    """Play the puzzle GAMES times as this persona -> list of words solved.

    words: (access, fame, level, length) each; crossing[i]: bitmask of the words that cross word i.
    The reader takes the surest word first, earns letters from solved words, retries a miss only
    once a new letter has appeared, and stops after `limit` misses in a row. Each word has one
    luck value per game, so more letters can rescue a word but plain repetition cannot.
    """
    n = len(words)
    chance = [[beliefs.solve(persona, a, nm, l, k / size) for k in range(crossing[i].bit_count() + 1)]
              for i, (a, nm, l, size) in enumerate(words)]
    out = []
    for luck in LUCK:
        solved, streak, missed_at, known = 0, 0, [-1] * n, [0] * n
        while streak < limit:
            best, pick = -1.0, -1
            for i in range(n):
                if not solved >> i & 1 and known[i] > missed_at[i] and chance[i][known[i]] > best:
                    best, pick = chance[i][known[i]], i
            if pick < 0:
                break
            if luck[pick] < best:
                solved |= 1 << pick
                streak = 0
                for i in range(n):
                    if crossing[i] >> pick & 1:
                        known[i] += 1
            else:
                missed_at[pick] = known[pick]
                streak += 1
        out.append(solved.bit_count())
    return out


def count_distribution(ps):
    """P(exactly k solved), treating words as independent. Rough, but fast enough to shortlist layouts."""
    d = [1.0]
    for p in ps:
        d = [(d[k] if k < len(d) else 0) * (1 - p) + (d[k - 1] * p if k else 0) for k in range(len(d) + 1)]
    return d
