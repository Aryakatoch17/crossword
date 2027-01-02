# A crossword engine that learns

One agent makes a 9×9, 8-word crossword from a day's news. Another plays it as three readers.
The creator improves itself from those plays alone.

```bash
python run.py --rounds 5 --final 3
```

That one command trains on 5 days, freezes the creator, then makes 3 puzzles from 3 later, unseen
days ending yesterday (UTC). It also has the *untrained* creator make puzzles for the same 3 days, as a control.

## Setup

Python 3.11+. News needs no key. For the models, use either:

- **Anthropic API:** `pip install -r requirements.txt`, then `ant auth login` or set `ANTHROPIC_API_KEY`
  (ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart) and set `CROSSWORD_LLM=sdk`
- **Claude Code:** a signed-in `claude` command. Nothing to install. This is used when no API key is set,
  and it is what the submitted run used. The API route is written but has not been run end to end.

Useful flags: `--end 2026-12-31` fixes the last news day, `--no-control` skips the control, `--out DIR`.

The submitted run is in `runs/submission/`. The write-up is `ONE_PAGER.md`.

## Output, in `runs/<time>/`

| File | What it is |
|---|---|
| `final/final-1.json` to `final-3.json` | the puzzles, with how each persona played them |
| `improvement_log.md`, `.json` | one entry per round: scores, diagnosis, what the creator changed |
| `evaluation.json` | trained against untrained creator on the same unseen days |
| `creator/v0.json` to `v5.json` | the creator's whole changeable state after each round |
| `rounds/`, `control/`, `traces/` | training and control puzzles; every guess with the letters known at the time |

## How it works

```
news day ─> candidate answers ─> many legal grids ─> best grid + clue levels ─> clues ─> 3 players
             (model + lessons)    (backtracking)       (learned solve model)     (model + lessons)  │
                    ▲                                          ▲                        ▲           │
                    └── lessons ───────────────────────────────┴── refit on all plays ──┴───────────┘
```

| File | Job |
|---|---|
| `engine/news.py` | one day of full articles; drops anything not dated that day |
| `engine/creator.py` | answers, plan, clues, editing, and learning |
| `engine/grid.py` | 9×9 layouts by seeded backtracking; no model involved |
| `engine/beliefs.py` | logistic regression: chance a given reader solves a given word |
| `engine/player.py` | the fixed player, and the referee that keeps the answers from it |

Every puzzle has to pass `check_puzzle.py` before it is written to its final path.

## Check it

```bash
python -m unittest discover -s tests
```

```bash
python check_puzzle.py runs/submission/final/*.json
```
