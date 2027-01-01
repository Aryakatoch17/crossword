"""The player. Fixed prompt, fixed model, no memory between puzzles.

Answers live only in `Referee`. The player model is sent a `view`, built from clues,
lengths, letters already earned and the persona's own reading, never from the answers.
"""
from concurrent.futures import ThreadPoolExecutor

from .llm import STR, ask, obj
from .personas import PERSONAS

MODEL = "claude-haiku-5-5"

SYSTEM = """You are {blurb}. For every other kind of news you only skim the headlines.
You are solving today's news crossword. Each turn, choose ONE open word and guess it.

- Start with what you are surest of; crossing letters will help with the rest.
- Use only what you read today (below), everyday general knowledge, and the letters in the grid.
- A guess must be one word, letters only, with exactly the stated length, and must fit the letters shown.
- If you have no real idea for any open word, pick one and leave the guess empty. Do not invent words.

ARTICLES YOU READ IN FULL
{full}

OTHER HEADLINES YOU SKIMMED
{heads}"""


def reading(persona, articles):
    """The persona's entire news context: own-topic articles in full, titles for the rest."""
    topic = PERSONAS[persona]["topic"]
    full = "\n\n".join(f"## {a['title']}\n{a['body']}" for a in articles if a["topic"] == topic)
    heads = "\n".join(f"- {a['title']}" for a in articles if a["topic"] != topic)
    return full, heads


class Referee:
    """Holds the answers, judges guesses, and reveals letters only for solved words."""

    def __init__(self, words):
        self.words = {w["id"]: w for w in words}
        self.solved, self.letters, self.last_miss = [], {}, {}

    def _cells(self, wid):
        w = self.words[wid]
        dr, dc = (0, 1) if w["direction"] == "across" else (1, 0)
        return [(w["row"] + dr * i, w["col"] + dc * i) for i in range(len(w["answer"]))]

    def pattern(self, wid):
        return "".join(self.letters.get(c, "_") for c in self._cells(wid))

    def open_words(self):
        """Unsolved words, minus any already missed with no new crossing letter since."""
        return [k for k in self.words if k not in self.solved
                and "_" in self.pattern(k) and self.last_miss.get(k, [None])[0] != self.pattern(k)]

    def view(self):
        lines = []
        for k in self.open_words():
            w, pat = self.words[k], self.pattern(k)
            line = f"{k} ({len(pat)} letters) {' '.join(pat)}  Clue: {w['clue']}"
            if k in self.last_miss:
                line += f"  [already wrong: {', '.join(g or 'blank' for g in self.last_miss[k][1])}]"
            lines.append(line)
        return "\n".join(lines)

    def legal(self, wid, guess):
        pat = self.pattern(wid)
        return guess == "" or (len(guess) == len(pat) and all(p in ("_", g) for p, g in zip(pat, guess)))

    def guess(self, wid, guess):
        if guess == self.words[wid]["answer"]:
            self.solved.append(wid)
            self.letters.update(zip(self._cells(wid), guess))
            return True
        tried = self.last_miss.get(wid, [None, []])[1]
        self.last_miss[wid] = [self.pattern(wid), tried + [guess]]
        return False

    def finish_crossed(self):
        """A word whose every letter came from crossings is filled in: it counts as solved."""
        done = [k for k in self.words if k not in self.solved and "_" not in self.pattern(k)]
        self.solved += done
        return done


def play(persona, words, articles, model=MODEL):
    """-> (play record in the puzzle format, trace with letters known at each guess)."""
    p = PERSONAS[persona]
    full, heads = reading(persona, articles)
    system = SYSTEM.format(blurb=p["blurb"], full=full, heads=heads)
    ref, attempts, trace, streak = Referee(words), [], [], 0
    while streak < p["limit"] and ref.open_words():
        options = ref.open_words()
        schema = obj(word={"type": "string", "enum": options}, guess=STR)
        note = ""
        for _ in range(2):
            out = ask(model, system, f"OPEN WORDS\n{ref.view()}{note}", schema, effort="low")
            wid = out["word"] if out["word"] in options else options[0]
            guess = "".join(ch for ch in out["guess"].upper() if "A" <= ch <= "Z")
            if ref.legal(wid, guess):
                break
            note = f"\n\n{guess} does not fit {wid} ({len(ref.pattern(wid))} letters: {ref.pattern(wid)}). Choose again."
            guess = ""  # a second misfit is entered as a blank
        pattern = ref.pattern(wid)
        right = ref.guess(wid, guess)
        attempts.append({"word": wid, "guess": guess})
        trace.append({"word": wid, "letters_known": pattern, "guess": guess, "correct": right})
        streak = 0 if right else streak + 1
        for k in ref.finish_crossed():
            attempts.append({"word": k, "guess": ref.words[k]["answer"]})
            trace.append({"word": k, "letters_known": ref.pattern(k), "guess": ref.words[k]["answer"], "correct": True})
    return ({"persona": persona, "attempts": attempts, "gave_up": streak >= p["limit"],
             "words_solved": len(ref.solved)}, trace)


def play_all(words, articles, model=MODEL):
    with ThreadPoolExecutor(len(PERSONAS)) as ex:
        res = list(ex.map(lambda q: play(q, words, articles, model), PERSONAS))
    return [r[0] for r in res], {r[0]["persona"]: r[1] for r in res}
