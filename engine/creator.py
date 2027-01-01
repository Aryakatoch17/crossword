"""The creator: picks answers from the day's news, lays them out, writes clues, then
rewrites its own state from how the personas played.

State (everything that changes between rounds):
  observations  every persona/word outcome so far; `Beliefs` is computed from these
  lessons       short rules the creator wrote for itself, fed back into its prompts
  ask           how many candidate answers of each fame it asks for per topic
  solved        mean words solved, round by round
  misses        raw forecast error of each round; `aim_error` turns them into a correction
"""
import math
import multiprocessing
import os
import re
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from . import grid
from .beliefs import LEVELS, Beliefs, access, count_distribution, simulate
from .llm import INT, STR, arr, ask, obj
from .personas import PERSONAS, TARGET

MODEL = "claude-opus-5-6"
MAX_LESSONS = 8
LAYOUTS, CHUNKS = 1200, 8  # layouts tried per puzzle, split over fixed seeds so results don't depend on the machine
FINALISTS = 5  # per chunk, judged by simulated games

LEVEL_TEXT = {
    1: "PLAIN: a clear everyday definition of the answer plus the story's key fact. Anyone can get it.",
    2: "STORY: leads with what happened in the news and gives only a broad hint at what sort of thing the answer is.",
    3: "SIDEWAYS: wordplay, double meaning or an indirect description, with one light nod to the story.",
    4: ("INSIDER: says clearly which story it is about and what is being asked for (a person, a place, a dish...), and "
        "asks for a detail only the article gives. Someone who read it thinks 'oh yes'; someone who did not has "
        "several plausible answers until crossing letters arrive. Never vague for the sake of it."),
}


def new_state():
    return {"version": 0, "observations": [], "lessons": [], "ask": {"everyone": 6, "followers": 6, "story": 6}, "misses": [], "solved": []}


def aim_error(state):
    """Words by which readers beat the creator's own forecasts, recent rounds first and shrunk towards 0.

    Choosing the layout a model likes best also chooses the one it is most wrong about, so forecasts
    come out biased. The creator learns the size of that bias and plans around it.
    """
    w = [0.8 ** i for i in range(len(state["misses"]))]
    return max(-1.0, min(1.0, sum(a * b for a, b in zip(w, reversed(state["misses"]))) / (sum(w) + 2)))


def _score(solved):
    """1 on target, falling away on both sides; takes fractions because forecasts are corrected by them."""
    off = max(TARGET[0] - solved, solved - TARGET[1], 0)
    return 1 - off if off < 1 else -0.1 * off + 0.1


def _lessons(state, kind):
    got = [f"- {l['text']}" for l in state["lessons"] if l["applies_to"] == kind]
    return "\nLessons you wrote for yourself after earlier puzzles:\n" + "\n".join(got) if got else ""


# ---------- 1. candidate answers ----------

PICK = """You choose answers for a daily news crossword. From the articles given, propose 18 answers.

Each answer must:
- be ONE word of 3 to 9 letters, A-Z only, that appears in its article exactly as you give it
- matter to that story, so that a clue about today's news leads to it
- be a word people enjoy filling in: a surname in the news, a place, a title, a vivid noun or verb. No filler
  ("said", "year"), no name that a reader of the article would not remember
- leave alone stories about deaths, violence, accidents or illness: this is a game
Use as many different articles as you can, with at most 2 answers from any one. Include both words that
are in headlines and words found only in article bodies. Favour 4 to 7 letters; they interlock best.
quality: 5 = delightful to solve, 3 = fine, 1 = dull.
fame: who would know the answer without reading this story. 3 = everyone (everyday words, world-famous names);
2 = people who follow that field; 1 = practically only readers of this story (a person, place, title or
ingredient it made memorable). Give {ask[everyone]} answers of fame 3, {ask[followers]} of fame 2 and {ask[story]} of fame 1.{lessons}"""


def _has_word(word, text):
    return re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", text, re.I) is not None


def candidates(state, articles):
    by_id = {a["id"]: a for a in articles}
    topics = list(dict.fromkeys(a["topic"] for a in articles))
    schema = obj(answers=arr(obj(answer=STR, article_id=INT, quality=INT, fame=INT)))

    def pick(topic):
        text = "\n\n".join(f"[article {a['id']}] {a['title']}\n{a['body']}" for a in articles if a["topic"] == topic)
        return ask(MODEL, PICK.format(ask=state["ask"], lessons=_lessons(state, "word_choice")), text, schema, effort="low")["answers"]

    with ThreadPoolExecutor(4) as ex:
        raw = [c for got in ex.map(pick, topics) for c in got]
    out, seen = [], set()
    for c in raw:
        word, art = c["answer"].strip().upper(), by_id.get(c["article_id"])
        if not art or not re.fullmatch(r"[A-Z]{3,9}", word) or word in seen:
            continue
        in_head = _has_word(word, art["title"])
        if not in_head and not _has_word(word, art["body"]):
            continue  # not really in that day's article
        seen.add(word)
        out.append({"answer": word, "article": art["id"], "topic": art["topic"], "in_headline": in_head, "fame": min(max(c["fame"], 1), 3),
                    "quality": min(max(c["quality"], 1), 5)})
    return out


# ---------- 2. layout and difficulty plan ----------

def _quick(beliefs, words, levels, crossed, shift):
    """Score averaged over personas, ignoring how a game unfolds."""
    total = 0.0
    for who, p in PERSONAS.items():
        d = count_distribution([beliefs.solve(who, access(p["topic"], w), w["fame"], l, 0.6 * c)
                                for w, l, c in zip(words, levels, crossed)])
        total += sum(x * _score(k + shift) for k, x in enumerate(d))
    return total / len(PERSONAS)


def _games(beliefs, words, levels, crossing):
    return {who: simulate(beliefs, who, p["limit"],
                          [(access(p["topic"], w), w["fame"], l, len(w["answer"])) for w, l in zip(words, levels)], crossing)
            for who, p in PERSONAS.items()}


def _simulated(beliefs, words, levels, crossing, shift):
    """Score averaged over simulated games."""
    runs = [n for g in _games(beliefs, words, levels, crossing).values() for n in g]
    return sum(_score(n + shift) for n in runs) / len(runs)


def _novelty(beliefs, words, levels):
    """Training rounds only: reward a spread of word/clue kinds that plays have said little about."""
    seen = {}
    for w, l in zip(words, levels):
        for p in PERSONAS.values():
            k = (access(p["topic"], w), w["fame"], l)
            seen[k] = seen.get(k, 0) + 1
    return 0.01 * sum(math.sqrt(beliefs.n.get(k, 0) + c) - math.sqrt(beliefs.n.get(k, 0)) for k, c in seen.items())


def _enjoyment(words, levels, crossed):
    counts = [sum(w["topic"] == p["topic"] for w in words) for p in PERSONAS.values()]
    return (0.02 * sum(w["quality"] for w in words) / len(words)
            + 0.03 * sum(crossed) / len(crossed)
            - 0.05 * sum(max(0, 2 - c) for c in counts)                        # every reader gets something
            - 0.05 * (max(0, levels.count(3) - 2) + max(0, levels.count(4) - 4))  # not a wall of riddles
            - 0.03 * (len(set(levels)) < 2))


def _tune(value, levels, sweeps):
    """Coordinate descent over clue levels."""
    cur = value(levels)
    for _ in range(sweeps):
        before = cur
        for i in range(len(levels)):
            for l in LEVELS:
                if l != levels[i]:
                    trial = levels[:i] + [l] + levels[i + 1:]
                    v = value(trial)
                    if v > cur + 1e-9:
                        levels, cur = trial, v
        if cur <= before + 1e-9:
            break
    return cur, levels


def _plan_chunk(state, cands, seed, explore, count):
    """Rate many layouts quickly, then simulate full games on the best few."""
    beliefs, shift = Beliefs(state["observations"]), aim_error(state)

    def rate(placed, fit, arg):
        words, crossed = [p[0] for p in placed], grid.crossed_share(placed)
        return lambda lv: (fit(beliefs, words, lv, arg, shift) + _enjoyment(words, lv, crossed)
                           + (_novelty(beliefs, words, lv) if explore else 0))

    ease = {w["answer"]: sum(beliefs.solve(who, access(p["topic"], w), w["fame"], 2, 0.2) for who, p in PERSONAS.items())
            / len(PERSONAS) for w in cands}
    short = []
    for n, placed in enumerate(grid.layouts(cands, seed, count, ease)):
        v, levels = _tune(rate(placed, _quick, grid.crossed_share(placed)), [2] * len(placed), 2)
        short.append((v, n, placed, levels))
    short.sort(key=lambda t: (-t[0], t[1]))
    done = [(*_tune(rate(pl, _simulated, grid.crossing_masks(pl)), lv, 2), pl) for _, _, pl, lv in short[:FINALISTS]]
    return max(done, key=lambda t: t[0], default=None)


def plan(state, cands, seed, explore):
    """Solve many legal grids, then keep the one the learned beliefs rate best."""
    with ProcessPoolExecutor(min(CHUNKS, os.cpu_count() or 1), mp_context=multiprocessing.get_context("spawn")) as ex:
        jobs = [ex.submit(_plan_chunk, state, cands, seed * 1000 + i, explore, LAYOUTS // CHUNKS) for i in range(CHUNKS)]
        found = [r for j in jobs if (r := j.result())]
    if not found:
        raise RuntimeError("no legal layout found for this day's candidates")
    _, levels, placed = max(found, key=lambda r: r[0])
    words = [p[0] for p in placed]
    games = _games(Beliefs(state["observations"]), words, levels, grid.crossing_masks(placed))
    return placed, {w["answer"]: l for w, l in zip(words, levels)}, {k: round(sum(g) / len(g), 2) for k, g in games.items()}


# ---------- 3. clues ----------

WRITE = """You write clues for a daily news crossword played by ordinary readers.

For each word you get its source article, the answer and a difficulty level:
{levels}

Every clue must:
- be true according to the article, and about that article's story
- point to this answer and no other word of the same length
- match the answer's grammar (number, tense, part of speech)
- not contain the answer, any form of it, or a word sharing its root
- be a short phrase under 100 characters, lively, no trailing full stop, no letter count
Be witty only where the story allows; never joke about death, illness or suffering.{lessons}"""

EDIT = """You are a strict crossword editor. For each clue, compare it with the article and the answer.
Set ok to false only for a real fault: a claim the article does not support, a clue that fits another
common word of that length equally well (judge as a reader of the article, given the letter count), a grammar mismatch, a giveaway of the answer's root, or a joke
in poor taste. Level 3 is meant to be sideways and level 4 to need the article; neither is a fault in itself.
Say what is wrong in one sentence, or leave problem empty."""


def _mechanical_fault(answer, clue):
    words = re.findall(r"[a-z]+", clue.lower())
    a = answer.lower()
    if a in "".join(words) or any(len(w) > 3 and (w in a or (len(a) > 4 and w[:5] == a[:5])) for w in words):
        return "the clue contains the answer or shares its root"
    return "the clue is longer than 110 characters" if len(clue) > 110 else ""


def write_clues(state, words, articles):
    """words: [{id, answer, article, level}] -> {id: clue}."""
    by_id = {a["id"]: a for a in articles}
    system = WRITE.format(levels="\n".join(f"{k} {v}" for k, v in LEVEL_TEXT.items()),
                          lessons=_lessons(state, "clue_writing"))
    clues, todo, faults = {}, {w["id"]: w for w in words}, {}
    for attempt in range(4):
        def brief(w):
            a, t = by_id[w["article"]], f"### {w['id']}  answer {w['answer']}  level {w['level']}\n"
            if w["id"] in faults:
                t += f"Your last clue: {clues[w['id']]}\nEditor's problem with it: {faults[w['id']]}\n"
            return t + f"Article: {a['title']}\n{a['body']}"

        ids = {"type": "string", "enum": list(todo)}
        got = ask(MODEL, system, "\n\n".join(map(brief, todo.values())), obj(clues=arr(obj(id=ids, clue=STR))))
        clues.update({c["id"]: c["clue"].strip().rstrip(".") for c in got["clues"] if c["id"] in todo})
        if set(todo) - set(clues):
            continue
        faults = {k: f for k, w in todo.items() if (f := _mechanical_fault(w["answer"], clues[k]))}
        hard = dict(faults)
        if attempt < 2:  # two editorial passes, then only mechanical faults can hold a clue back
            check = [w for k, w in todo.items() if k not in faults]
            if check:
                text = "\n\n".join(f"### {w['id']}  answer {w['answer']}  level {w['level']}\nClue: {clues[w['id']]}\n"
                                   f"Article: {by_id[w['article']]['title']}\n{by_id[w['article']]['body']}" for w in check)
                rep = ask(MODEL, EDIT, text, obj(reviews=arr(obj(id=ids, ok={"type": "boolean"}, problem=STR))), effort="low")
                faults.update({r["id"]: r["problem"] or "unclear" for r in rep["reviews"] if not r["ok"] and r["id"] not in hard})
        todo = {k: w for k, w in todo.items() if k in faults}
        if not todo:
            return clues
    if any(_mechanical_fault(w["answer"], clues.get(w["id"], w["answer"])) for w in words):
        raise RuntimeError("could not write clean clues")
    return clues


def create(state, articles, puzzle_id, day, seed, explore):
    """-> (puzzle without plays, design notes kept out of the puzzle file)."""
    cands = candidates(state, articles)
    placed, level_of, predicted = plan(state, cands, seed, explore)
    rows, words = grid.render(placed)
    clues = write_clues(state, [{"id": i, "answer": w["answer"], "article": w["article"], "level": level_of[w["answer"]]}
                                for i, w, *_ in words], articles)
    by_id = {a["id"]: a for a in articles}
    puzzle = {"puzzle_id": puzzle_id, "news_date": day, "grid": rows, "words": [
        {"id": i, "direction": d, "row": r, "col": c, "answer": w["answer"], "clue": clues[i], "topic": w["topic"],
         "source": {k: by_id[w["article"]][k] for k in ("title", "url", "published_date")}}
        for i, w, r, c, d in words]}
    design = {"candidates": len(cands), "creator_version": state["version"],
              "raw_forecast": predicted,
              "forecast": {k: round(min(v + aim_error(state), 8), 1) for k, v in predicted.items()},
              "words": {i: {"answer": w["answer"], "level": level_of[w["answer"]], "in_headline": w["in_headline"],
                            "fame": w["fame"],
                            "topic": w["topic"]} for i, w, *_ in words}}
    return puzzle, design


# ---------- 4. learning ----------

REFLECT = """You create news crosswords and are reviewing how three readers played your latest one. Your aim is that
EACH reader solves 5 or 6 of the 8 words: fewer is too hard, more is too easy.

A separate statistical model already learns how solvable each kind of word is and picks the mix. Your job is
what numbers miss: how words were chosen and how clues were worded. Look at the actual wrong guesses, blanks,
and letters known at the time, and say what caused them.

Judge the puzzle as a whole. Each reader is SUPPOSED to miss 2 or 3 words, so a missed word is not a mistake in
itself; it is one only if the clue was wrong, ambiguous to someone who read the story, or misleading about what
kind of answer it wants. The table of solve rates shows which kinds of word and clue readers have really missed.
{direction}

Then update your lessons. keep: the numbers of earlier lessons that still hold (drop any this round contradicts
or that overlap). new: at most 3 new ones, only with evidence here; keep plus new must not exceed {n}.
A lesson is one general instruction of at most 30 words that you can act on when choosing words or writing clues,
with no answers or stories from this puzzle. Say nothing about how many words of a kind to use; the model decides
that. Keep the clue levels distinct: plain clues should stay easy and insider clues hard but fair.
applies_to is word_choice or clue_writing. diagnosis: at most 80 words."""


def _direction(plays, past):
    """What lessons may do to difficulty, given this round and the ones before it."""
    solved = [sum(p["words_solved"] for p in plays) / len(plays)] + past[::-1]
    w = [0.7 ** i for i in range(len(solved))]
    avg = sum(a * b for a, b in zip(w, solved)) / sum(w)
    head = f"Lately readers solve {avg:.1f} words on average against an aim of 5.5. "
    if avg > 5.9:
        return head + ("That is TOO EASY, so no lesson may make puzzles easier: do not advise avoiding little-known answers "
                       "or adding extra hints. Drop earlier lessons that do.")
    if avg < 5.1:
        return head + "That is TOO HARD, so no lesson may make puzzles harder. Drop earlier lessons that do."
    return head + "That is about right, so lessons should improve fairness and fun and leave difficulty where it is."


def _rates(obs):
    """Solve rates so far, by whether the reader could have seen the answer, its fame and the clue level."""
    t = {}
    for o in obs:
        s = t.setdefault((o["access"], o["fame"], o["level"]), [0, 0])
        s[0] += o["solved"]
        s[1] += 1
    return [f"{a}, fame {f}, level {l}: {s} of {n}" for (a, f, l), (s, n) in sorted(t.items())]


def observe(round_no, design, traces):
    obs = []
    for who, trace in traces.items():
        last = {t["word"]: t for t in trace}  # a word tried twice counts once, by its last attempt
        for wid, t in last.items():
            w, pat = design["words"][wid], t["letters_known"]
            if "_" in pat:  # a word filled in entirely by its crossings tells us nothing
                obs.append({"round": round_no, "persona": who, "access": access(PERSONAS[who]["topic"], w), "fame": w["fame"],
                            "level": w["level"], "known": round(1 - pat.count("_") / len(pat), 2), "solved": int(t["correct"])})
    return obs


def _retune_ask(ask, plays):
    """Too easy: ask for more story-only words and fewer everyday ones. Too hard: the reverse."""
    gap = sum(p["words_solved"] for p in plays) / len(plays) - sum(TARGET) / 2
    move = max(-3, min(3, round(gap)))
    hard = max(3, min(10, ask["story"] + move))
    return {"everyone": ask["everyone"] - (hard - ask["story"]), "followers": ask["followers"], "story": hard}


def learn(state, round_no, puzzle, design, plays, traces):
    """-> (next state, record of what changed and why)."""
    obs = observe(round_no, design, traces)
    old = Beliefs(state["observations"])
    nxt = {"version": state["version"] + 1, "observations": state["observations"] + obs, "lessons": state["lessons"],
           "ask": _retune_ask(state["ask"], plays),
           "misses": state["misses"] + [round(sum(p["words_solved"] - design["raw_forecast"][p["persona"]] for p in plays) / len(plays), 2)],
           "solved": state["solved"] + [round(sum(p["words_solved"] for p in plays) / len(plays), 2)]}
    new = Beliefs(nxt["observations"])

    lines = ["WORDS"]
    for w in puzzle["words"]:
        d = design["words"][w["id"]]
        lines.append(f"{w['id']} {w['answer']} | level {d['level']} | fame {d['fame']} | {w['topic']} | "
                     f"{'answer is in the headline' if d['in_headline'] else 'answer only in the article body'} | "
                     f"clue: {w['clue']} | headline: {w['source']['title']}")
    for pl in plays:
        lines.append(f"\n{pl['persona']} solved {pl['words_solved']} of 8 (gave up: {pl['gave_up']})")
        lines += [f"  {t['word']} with {t['letters_known']}: {t['guess'] or '(blank)'} {'right' if t['correct'] else 'WRONG'}"
                  for t in traces[pl["persona"]]]
    lines += ["\nSOLVE RATES SO FAR (headline: answer was in a headline; article: reader read that article in full; "
              "hidden: reader saw only its headline)"] + _rates(nxt["observations"])
    lines.append("\nYOUR CURRENT LESSONS")
    lines += [f"{i}. ({l['applies_to']}) {l['text']}" for i, l in enumerate(state["lessons"], 1)] or ["(none yet)"]
    out = ask(MODEL, REFLECT.format(n=MAX_LESSONS, direction=_direction(plays, state["solved"])), "\n".join(lines),
              obj(diagnosis=STR, keep=arr(INT), new=arr(obj(applies_to={"type": "string", "enum": ["word_choice", "clue_writing"]}, text=STR))))
    answers = [w["answer"] for w in puzzle["words"]]
    # A lesson quoting one of today's answers is a memory of this puzzle, not a rule.
    fresh = [l for l in out["new"] if not any(re.search(rf"\b{a}\b", l["text"]) for a in answers)][:3]
    kept = [l for i, l in enumerate(state["lessons"], 1) if i in out["keep"]][:MAX_LESSONS - len(fresh)]
    nxt["lessons"] = kept + fresh

    before, after = {l["text"] for l in state["lessons"]}, {l["text"] for l in nxt["lessons"]}
    a, b = old.table(), new.table()
    change = {
        "diagnosis": out["diagnosis"],
        "solve_chance_changes": {k: [a[k], b[k]] for k in a if abs(a[k] - b[k]) >= 0.05},
        "learned_weights": {k: round(v, 2) for k, v in sorted(new.w.items(), key=lambda t: -abs(t[1])) if "*" not in k},
        "forecast_correction": [round(aim_error(state), 2), round(aim_error(nxt), 2)],
        "candidate_mix": [state["ask"], nxt["ask"]],
        "lessons_added": [l for l in nxt["lessons"] if l["text"] not in before],
        "lessons_dropped": [l for l in state["lessons"] if l["text"] not in after],
    }
    return nxt, change
