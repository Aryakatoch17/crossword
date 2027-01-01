import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_puzzle import check
from engine import creator, grid, news, player
from engine.beliefs import Beliefs, count_distribution, simulate

WORDS = ("TRAILER WICKET ALBUM BUDGET MERGER SINGER ACTOR MEDAL SENATE TARIFF GUITAR STRIKER PENALTY MINISTER OSCAR "
         "TREATY BOWLER DRUMMER CHIPS ROBOT GLACIER PLANET RECIPE TEMPLE COACH SERIES DEBATE MARKET REMAKE ENCORE").split()
POOL = [{"answer": w, "article": i, "topic": ("sports", "entertainment", "current_affairs", "other")[i % 4],
         "in_headline": i % 3 == 0, "fame": i % 3 + 1, "quality": 3} for i, w in enumerate(WORDS)]
ARTICLES = [{"id": i, "topic": c["topic"], "title": f"Title {i}" + (f" {c['answer']}" if c["in_headline"] else ""),
             "body": f"BODY{i} {c['answer']}", "url": "https://x.test/a", "published_date": "2026-01-02"} for i, c in enumerate(POOL)]


def fake_creator(model, system, user, schema, effort="medium", tries=4):
    props = schema["properties"]
    if "answers" in props:
        return {"answers": [{"answer": c["answer"], "article_id": c["article"], "quality": 3, "fame": c["fame"]} for c in POOL if f"[article {c['article']}]" in user]}
    if "clues" in props:
        return {"clues": [{"id": k, "clue": "Zzz"} for k in props["clues"]["items"]["properties"]["id"]["enum"]]}
    if "reviews" in props:
        return {"reviews": []}
    return {"diagnosis": "d", "keep": [], "new": [{"applies_to": "clue_writing", "text": "Be specific"}]}


class Engine(unittest.TestCase):
    def build(self):
        with mock.patch.object(creator, "ask", fake_creator), mock.patch.object(creator, "LAYOUTS", 40):
            return creator.create(creator.new_state(), ARTICLES, "t", "2026-01-02", 1, True)

    def play(self, puzzle, reply):
        sent = []

        def ask(model, system, user, schema, effort="medium", tries=4):
            sent.append(system + user)
            return reply(schema["properties"]["word"]["enum"], user)
        with mock.patch.object(player, "ask", ask):
            return (*player.play_all(puzzle["words"], ARTICLES), sent)

    def test_layouts_pass_checker_and_are_deterministic(self):
        a = grid.layouts(POOL, 3, 40)
        self.assertGreater(len(a), 20)
        self.assertEqual([grid.render(x) for x in a], [grid.render(x) for x in grid.layouts(POOL, 3, 40)])
        for placed in a:
            rows, words = grid.render(placed)
            p = {"puzzle_id": "t", "news_date": "2026-01-02", "grid": rows, "plays": [], "words": [
                {"id": i, "direction": d, "row": r, "col": c, "answer": w["answer"], "clue": "", "topic": "other",
                 "source": {"url": "http", "published_date": "2026-01-02"}} for i, w, r, c, d in words]}
            self.assertEqual(check(p), ["need one play per persona"])

    def test_plays_match_checker(self):
        puzzle, _ = self.build()
        key = {w["id"]: w["answer"] for w in puzzle["words"]}
        for reply, n in ((lambda ids, _: {"word": ids[0], "guess": key[ids[0]].lower()}, 8), (lambda ids, _: {"word": ids[0], "guess": ""}, 0)):
            puzzle["plays"], _, _ = self.play(puzzle, reply)
            self.assertEqual(check(puzzle), [])
            self.assertEqual([p["words_solved"] for p in puzzle["plays"]], [n] * 3)
            self.assertEqual([p["gave_up"] for p in puzzle["plays"]], [n == 0] * 3)
        self.assertEqual([len(p["attempts"]) for p in puzzle["plays"]], [3, 4, 6])

    def test_player_sees_only_its_reading_and_no_answers(self):
        for persona, p in player.PERSONAS.items():
            full, heads = player.reading(persona, ARTICLES)
            for a in ARTICLES:
                self.assertEqual(f"BODY{a['id']} " in full, a["topic"] == p["topic"])
                self.assertNotIn(f"BODY{a['id']} ", heads)
        puzzle, _ = self.build()
        ref = player.Referee(puzzle["words"])
        for w in puzzle["words"]:
            self.assertNotIn(w["answer"], ref.view())
            self.assertNotIn(w["source"]["title"], ref.view())

    def test_missed_word_reopens_only_with_new_letters(self):
        puzzle, _ = self.build()
        ref = player.Referee(puzzle["words"])
        first = puzzle["words"][0]
        ref.guess(first["id"], "")
        self.assertNotIn(first["id"], ref.open_words())
        mine = set(ref._cells(first["id"]))
        other = next(w for w in puzzle["words"][1:] if mine & set(ref._cells(w["id"])))
        ref.guess(other["id"], other["answer"])
        self.assertIn(first["id"], ref.open_words())

    def test_beliefs_start_flat_and_follow_evidence(self):
        self.assertEqual(round(Beliefs().solve("", "hidden", 2, 2, 0) - Beliefs().solve("", "headline", 2, 2, 0), 6), 0)
        obs = [{"round": 1, "persona": "sports_fan", "access": a, "fame": 2, "known": 0.2, "level": 2, "solved": s}
               for a, s in (("headline", 1), ("hidden", 0)) for _ in range(6)]
        b = Beliefs(obs)
        self.assertGreater(b.solve("", "headline", 2, 2, 0.2), 0.8)
        self.assertLess(b.solve("", "hidden", 2, 2, 0.2), 0.35)
        self.assertAlmostEqual(sum(count_distribution([0.3, 0.9, 0.5])), 1)

    def test_simulated_reader_gives_up(self):
        class Sure:
            def __init__(self, p): self.p = p
            def solve(self, *a): return self.p
        words = [("hidden", 2, 2, 5)] * 8
        self.assertEqual(set(simulate(Sure(1.0), "sports_fan", 3, words, [0] * 8)), {8})
        self.assertEqual(set(simulate(Sure(0.0), "sports_fan", 3, words, [0] * 8)), {0})
        mean = lambda limit: sum(simulate(Sure(0.5), "x", limit, words, [0] * 8))
        self.assertLess(mean(3), mean(6))

    def test_learn_updates_state(self):
        puzzle, design = self.build()
        plays, traces, _ = self.play(puzzle, lambda ids, _: {"word": ids[0], "guess": ""})
        with mock.patch.object(creator, "ask", fake_creator):
            st, change = creator.learn(creator.new_state(), 1, puzzle, design, plays, traces)
        self.assertEqual((st["version"], len(st["observations"]), len(st["lessons"])), (1, 13, 1))
        self.assertTrue(change["solve_chance_changes"])

    def test_news_enforces_date(self):
        u = news.NIE + "/sport/cricket/2026/Jan/{}/a-win"
        self.assertEqual(news.queue([u.format("02"), u.format("01")], "2026-01-02", "sports"), [u.format("02")])

        def page(day, n=300):
            return '<script type="application/ld+json">' + json.dumps({"@type": "NewsArticle", "headline": "Team wins",
                   "datePublished": day + "T10:00:00Z", "articleBody": "word " * n}) + "</script>"
        self.assertEqual(news.parse(page("2026-01-02"), "u", "2026-01-02", "sports")["published_date"], "2026-01-02")
        self.assertIsNone(news.parse(page("2026-01-01"), "u", "2026-01-02", "sports"))
        self.assertIsNone(news.parse(page("2026-01-02", 20), "u", "2026-01-02", "sports"))


if __name__ == "__main__":
    unittest.main()
