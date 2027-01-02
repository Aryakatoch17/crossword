# A crossword engine that learns: one page

**Result.** On 3 unseen days, the trained creator put 5 of 9 plays on target (5 or 6 words), against 3 of 9 for the
untrained creator on the same days. The average miss fell from 1.11 words to 0.44. With one extra play of each
puzzle it was 9 of 18 against 6 of 18.

| Words solved (sports / entertainment / current affairs) | 30 Dec | 31 Dec | 1 Jan |
|---|---|---|---|
| Trained creator (the 3 puzzles submitted) | 5 / 4 / 5 | 7 / 6 / 7 | 5 / 5 / 4 |
| Untrained creator | 8 / 8 / 7 | 8 / 8 / 7 | 5 / 6 / 6 |

## Key choices
- **News:** The New Indian Express, Cinema Express and Indulge Express. They have a sitemap per day, full text and exact
  dates, and no AI restriction in robots.txt.
- **Code builds the grid; the model only handles words and clues.** Backtracking tries up to 1,200 legal layouts per puzzle.
- **Two kinds of learning.** A small logistic regression learns who solves what. It simulates whole games, including
  giving up, to pick the layout and clue levels. Claude Opus 5.6 reads the wrong guesses and writes itself up to 8 short lessons.
- **The player is Claude Haiku 5.5**, a smaller model, since a stronger one would solve even more. It gets clues,
  earned letters and its own reading. Code holds the answers.

## What I rejected
- **A model drawing the grid:** unreliable, and code does it exactly.
- **Test-playing final puzzles and keeping the best:** it would hit the target without the creator having learned anything.
- **Treating words as independent:** misses cascade, so early versions swung from 1 to 8 words.
- **The Guardian:** its robots.txt rules out use with LLMs.

## What the creator learned
- It started too easy: 8, 8, 8 in rounds 1 and 2. By round 5 it was 5, 7, 7.
- Readers almost never miss a word they could have read about. Difficulty comes from answers found only in an article
  *outside* a reader's own topic. It went from asking for 6 such story-only words per topic to 10.
- Clues were easy because they gave two routes to the answer. Its lessons now say to use one.

## Is the improvement real?
Probably, but the evidence is small: 3 days, and the player varies between plays. On 1 January the untrained creator
did better (3 of 3 on target against 2 of 3). Every trained final missed the target for at least one persona. I designed the system using
rehearsals on earlier news (27 Nov to 20 Dec). A first attempt at the real run hit a usage limit in round 4; I discarded it and ran
everything again from scratch, with one command. Its training days overlapped this run's, but nothing it learned was carried over.

## Where the player is unlike a person
- It has perfect recall of everything it "read"; a person skims and forgets.
- It knows far more general knowledge than a casual fan, so puzzles must lean on little-known names. That is the
  main cost to fun: answers like ROWTA or NINI would frustrate many real solvers.
- It never gets bored, and is told at once whether a guess is right.

**Next:** test with real people, give the player imperfect memory, and cap obscure names per puzzle.
