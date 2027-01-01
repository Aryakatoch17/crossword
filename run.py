"""One command for the whole assignment:  python run.py --rounds 5 --final 3

Trains the creator on `rounds` days, freezes it, then makes one puzzle for each of `final`
later, unseen days ending yesterday. As a control, the untrained creator makes puzzles for
the same final days. Nothing is regenerated or picked by score.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from engine import creator, llm, player
from engine.news import fetch_day
from engine.personas import PERSONAS, TARGET

ROOT = Path(__file__).resolve().parent


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def save_puzzle(path, puzzle):
    """The hard gate: a puzzle reaches `path` only if check_puzzle.py passes it."""
    if any(w["source"]["published_date"] != puzzle["news_date"] for w in puzzle["words"]):
        raise RuntimeError(f"{path.name}: a source is not from {puzzle['news_date']}")
    tmp = path.with_name(path.name + ".unchecked")
    write_json(tmp, puzzle)
    r = subprocess.run([sys.executable, str(ROOT / "check_puzzle.py"), str(tmp)], capture_output=True, text=True)
    if r.returncode:
        tmp.unlink()
        raise RuntimeError(f"{path.name} rejected:\n{r.stdout}{r.stderr}")
    os.replace(tmp, path)


def scores(plays):
    return {p["persona"]: p["words_solved"] for p in plays}


def on_target(s):
    return sum(TARGET[0] <= v <= TARGET[1] for v in s.values())


def off_by(s):
    """Mean distance from the 5-6 band."""
    return sum(max(TARGET[0] - v, v - TARGET[1], 0) for v in s.values()) / len(s)


def make_and_play(state, day, puzzle_id, path, seed, explore, replays=0):
    articles, t0 = fetch_day(day), time.time()
    puzzle, design = creator.create(state, articles, puzzle_id, day, seed, explore)
    t1 = time.time()
    plays, traces = player.play_all(puzzle["words"], articles)
    t2 = time.time()
    puzzle["plays"] = plays
    save_puzzle(path, puzzle)
    extra = [scores(player.play_all(puzzle["words"], articles)[0]) for _ in range(replays)]
    s = scores(plays)
    print(f"  {puzzle_id} {day}: " + ", ".join(f"{k} {v}" for k, v in s.items()) + f"  | forecast {design['forecast']}  | create {t1 - t0:.0f}s, play {t2 - t1:.0f}s", flush=True)
    return puzzle, design, plays, traces, extra


def log_markdown(log):
    out = ["# Improvement log", "", "Written by `run.py`. Target: each persona solves 5 or 6 of 8.", ""]
    for e in log:
        out += [f"## Round {e['round']}: news of {e['news_date']}", "",
                "| Persona | Solved | Creator's forecast | Gave up |", "|---|---|---|---|"]
        out += [f"| {k} | {v} | {e['forecast'][k]} | {'yes' if e['gave_up'][k] else 'no'} |" for k, v in e["solved"].items()]
        out += ["", f"Words: {e['mix']}", "", f"**Diagnosis.** {e['changed']['diagnosis']}", "", "**What the creator changed**", ""]
        ch = sorted(e["changed"]["solve_chance_changes"].items(), key=lambda t: -abs(t[1][1] - t[1][0]))
        out += [f"- Believed solve chance, {k}: {a} -> {b}" for k, (a, b) in ch[:6]]
        out += [f"- ({len(ch) - 6} smaller belief changes are in improvement_log.json)"] if len(ch) > 6 else []
        was, now = e["changed"]["forecast_correction"]
        out.append(f"- Correction to its own forecasts, in words solved: {was:+} -> {now:+}")
        was, now = e["changed"]["candidate_mix"]
        if was != now:
            out.append(f"- Candidate answers asked for per topic (everyone / followers / this story only): {' / '.join(map(str, was.values()))} -> {' / '.join(map(str, now.values()))}")
        out += [f"- New lesson ({l['applies_to']}): {l['text']}" for l in e["changed"]["lessons_added"]]
        out += [f"- Dropped lesson: {l['text']}" for l in e["changed"]["lessons_dropped"]]
        out.append("")
    return "\n".join(out)


def mix(design):
    ws = design["words"].values()
    return (f"{sum(w['in_headline'] for w in ws)} with the answer in a headline, {sum(not w['in_headline'] for w in ws)} only in an article; "
            "clue levels " + "/".join(str(sum(w["level"] == l for w in ws)) for l in (1, 2, 3, 4)) + " (plain/story/sideways/insider); "
            f"fame " + "/".join(str(sum(w["fame"] == f for w in ws)) for f in (3, 2, 1)) + " (everyone/followers/this story only); topics "
            + ", ".join(f"{t} {n}" for t in ("sports", "entertainment", "current_affairs", "other") if (n := sum(w["topic"] == t for w in ws))))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--final", type=int, default=3)
    ap.add_argument("--end", type=date.fromisoformat, default=datetime.now(timezone.utc).date() - timedelta(days=1),
                    help="last final day (default: yesterday, UTC)")
    ap.add_argument("--replays", type=int, default=2, help="extra plays of each final and control puzzle, for evaluation only")
    ap.add_argument("--no-control", action="store_true", help="skip the untrained creator on the final days")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S"))
    a = ap.parse_args()
    if a.out.exists() and any(a.out.iterdir()):
        sys.exit(f"{a.out} is not empty")

    total = a.rounds + a.final
    days = [(a.end - timedelta(days=total - 1 - i)).isoformat() for i in range(total)]
    train, final = days[:a.rounds], days[a.rounds:]
    print(f"backend {llm.pick_backend()}; creator {creator.MODEL}, player {player.MODEL}\ntrain {train}\nfinal {final}", flush=True)
    for d in days:  # fail before spending anything if a day's news is missing
        fetch_day(d)

    state, log = creator.new_state(), []
    write_json(a.out / "creator" / "v0.json", state)
    for n, day in enumerate(train, 1):
        puzzle, design, plays, traces, _ = make_and_play(state, day, f"round-{n}", a.out / "rounds" / f"round-{n}.json", a.seed + n, True)
        state, change = creator.learn(state, n, puzzle, design, plays, traces)
        write_json(a.out / "creator" / f"v{n}.json", state)
        write_json(a.out / "traces" / f"round-{n}.json", {"design": design, "traces": traces})
        log.append({"round": n, "news_date": day, "solved": scores(plays), "forecast": design["forecast"],
                    "gave_up": {p["persona"]: p["gave_up"] for p in plays}, "mix": mix(design), "changed": change})
        write_json(a.out / "improvement_log.json", log)
        (a.out / "improvement_log.md").write_text(log_markdown(log), encoding="utf-8")

    def evaluate(job):
        name, st, i, day = job
        sub = "final" if name == "trained" else "control"
        pid = f"final-{i}" if name == "trained" else f"control-{i}"
        _, design, plays, traces, extra = make_and_play(st, day, pid, a.out / sub / f"{pid}.json", a.seed + 100 + i, False, a.replays)
        write_json(a.out / "traces" / f"{pid}.json", {"design": design, "traces": traces})
        return name, {"puzzle": pid, "news_date": day, "solved": scores(plays), "forecast": design["forecast"], "mix": mix(design), "replays": extra}

    jobs = [("trained", state, i, d) for i, d in enumerate(final, 1)]
    if not a.no_control:
        jobs += [("untrained", creator.new_state(), i, d) for i, d in enumerate(final, 1)]
    result = {}
    with ThreadPoolExecutor(3) as ex:
        for name, r in ex.map(evaluate, jobs):
            result.setdefault(name, {"puzzles": []})["puzzles"].append(r)
    for r in result.values():
        first = [p["solved"] for p in r["puzzles"]]
        every = first + [s for p in r["puzzles"] for s in p["replays"]]
        r["first_play"] = {"on_target": f"{sum(map(on_target, first))}/{len(first) * len(PERSONAS)}",
                           "mean_words_off_target": round(sum(map(off_by, first)) / len(first), 2)}
        r["all_plays"] = {"on_target": f"{sum(map(on_target, every))}/{len(every) * len(PERSONAS)}",
                          "mean_words_off_target": round(sum(map(off_by, every)) / len(every), 2)}
    write_json(a.out / "evaluation.json", {"results": result, "models": {"creator": creator.MODEL, "player": player.MODEL}, "usage": llm.USAGE})
    for name, r in result.items():
        print(name, r["first_play"], "with replays", r["all_plays"])
    print(f"done: {a.out}")


if __name__ == "__main__":
    main()
