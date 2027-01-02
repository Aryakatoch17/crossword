# Improvement log

Written by `run.py`. Target: each persona solves 5 or 6 of 8.

## Round 1: news of 2026-12-25

| Persona | Solved | Creator's forecast | Gave up |
|---|---|---|---|
| sports_fan | 8 | 5.3 | no |
| entertainment_fan | 8 | 5.4 | no |
| current_affairs_fan | 8 | 5.4 | no |

Words: 3 with the answer in a headline, 5 only in an article; clue levels 3/2/0/3 (plain/story/sideways/insider); fame 2/4/2 (everyone/followers/this story only); topics sports 3, entertainment 2, current_affairs 2, other 1

**Diagnosis.** All three readers solved 8 of 8 with no wrong guesses, many from blank or nearly blank grids. Even hidden, low-fame, level 4 answers fell, because clues stacked several unique identifiers: a full name's other half, a definition plus a news hook, or opponent, title and hometown together. Level 4 clues read like lookup facts, so any one detail sufficed. Level 2 clues also gave a full definition after the news hint. Difficulty labels did not change how directly clues pointed to answers.

**What the creator changed**

- Believed solve chance, headline, fame 1, level 4: 0.45 -> 0.97
- Believed solve chance, hidden, fame 1, level 4: 0.45 -> 0.97
- Believed solve chance, article, fame 1, level 4: 0.45 -> 0.96
- Believed solve chance, headline, fame 1, level 3: 0.53 -> 0.95
- Believed solve chance, hidden, fame 1, level 3: 0.53 -> 0.95
- Believed solve chance, headline, fame 2, level 4: 0.57 -> 0.98
- (30 smaller belief changes are in improvement_log.json)
- Correction to its own forecasts, in words solved: +0.0 -> +0.87
- Candidate answers asked for per topic (everyone / followers / this story only): 6 / 6 / 6 -> 4 / 6 / 8
- New lesson (clue_writing): In insider clues, give only one identifying detail from the story, plus the kind of answer wanted; never stack opponent, title, place and date together.
- New lesson (clue_writing): Above the plain level, do not pair a full dictionary definition with a news hook; use one fair route to the answer, and keep double routes for plain clues.
- New lesson (word_choice): For insider slots, prefer names or terms found only in the article body that cannot be recalled from general knowledge or completed from a famous partner's name.

## Round 2: news of 2026-12-26

| Persona | Solved | Creator's forecast | Gave up |
|---|---|---|---|
| sports_fan | 8 | 8 | no |
| entertainment_fan | 8 | 8 | no |
| current_affairs_fan | 8 | 8 | no |

Words: 2 with the answer in a headline, 6 only in an article; clue levels 1/3/2/2 (plain/story/sideways/insider); fame 4/1/3 (everyone/followers/this story only); topics sports 2, entertainment 3, current_affairs 2, other 1

**Diagnosis.** All three readers solved 8 of 8 with no wrong guesses, often with no letters known, so the puzzle was far too easy. Several clues above plain level gave two routes: wordplay or a general-knowledge hook plus the story fact (the 'kiss' idiom, the regal title, morning plus shortened March, spy-speak). Others named a partner, first name or film that led straight to the answer. Even obscure body-only names fell without the article, so obscurity alone did not add difficulty.

**What the creator changed**

- Correction to its own forecasts, in words solved: +0.87 -> +0.58
- Candidate answers asked for per topic (everyone / followers / this story only): 4 / 6 / 8 -> 2 / 6 / 10
- New lesson (clue_writing): Above the plain level, do not supply the answer's first name, film or team alongside their role; describe the person or thing by one action reported in the story.
- New lesson (clue_writing): In insider clues, never add wordplay, idioms or synonyms that spell out the answer beside the story fact; the story fact alone should be the route.
- New lesson (word_choice): For harder slots, choose body-only answers with several plausible rivals of the same type and length, so general knowledge and a few crossing letters do not settle them.

## Round 3: news of 2026-12-27

| Persona | Solved | Creator's forecast | Gave up |
|---|---|---|---|
| sports_fan | 7 | 8 | no |
| entertainment_fan | 8 | 8 | no |
| current_affairs_fan | 7 | 8 | no |

Words: 3 with the answer in a headline, 5 only in an article; clue levels 2/2/2/2 (plain/story/sideways/insider); fame 2/4/2 (everyone/followers/this story only); topics sports 3, entertainment 3, current_affairs 2

**Diagnosis.** Too easy: 7, 8 and 7 solved. Only DAFOE was missed, left blank twice even with A and E known; its clue gave one reported action and no name or film. Every other word fell, often with few or no crossings. ARATTAI's clue described a category with one obvious member, IRANDU's asked for a number from a tiny set, and BARODA's anagram confirmed a headline fact. PUNE was a familiar short city name. No clue drew a wrong guess, so none looks misleading.

**What the creator changed**

- Believed solve chance, hidden, fame 2, level 3: 0.98 -> 0.5
- Believed solve chance, hidden, fame 1, level 3: 0.98 -> 0.86
- Believed solve chance, article, fame 2, level 3: 0.98 -> 0.89
- Believed solve chance, hidden, fame 3, level 3: 0.99 -> 0.91
- Believed solve chance, hidden, fame 2, level 4: 0.99 -> 0.93
- Believed solve chance, hidden, fame 2, level 2: 0.99 -> 0.94
- Correction to its own forecasts, in words solved: +0.58 -> +0.26
- New lesson (clue_writing): Above the plain level, do not describe the answer by a category with only one well-known member; name a broader type and let the reported event identify it.
- New lesson (word_choice): For harder slots, avoid answers from small closed sets, such as number words or familiar host cities, because the type alone plus a letter or two gives them away.

## Round 4: news of 2026-12-28

| Persona | Solved | Creator's forecast | Gave up |
|---|---|---|---|
| sports_fan | 6 | 6.4 | no |
| entertainment_fan | 8 | 6.8 | no |
| current_affairs_fan | 4 | 6.5 | no |

Words: 0 with the answer in a headline, 8 only in an article; clue levels 1/2/4/1 (plain/story/sideways/insider); fame 0/6/2 (everyone/followers/this story only); topics sports 2, entertainment 3, current_affairs 2, other 1

**Diagnosis.** Scores of 6, 8 and 4 average 6.0, slightly easy. Two clues caused unfair misses. "Mind-bending film" fitted INCEPTION better than INCENDIES, trapping two readers. "Housemate Dhanush calls a good friend" read as asking for a nickname, drawing MACHAN twice and FRIEND once. Meanwhile ONIGIRI, MAJHI and STANTON fell to everyone, often with few letters, because a full description, surname meaning or wordplay gave a route without the story. ARONIAN and INDORE each beat only one reader, which is fair difficulty.

**What the creator changed**

- Believed solve chance, hidden, fame 2, level 2: 0.94 -> 0.52
- Believed solve chance, hidden, fame 1, level 2: 0.99 -> 0.64
- Believed solve chance, hidden, fame 2, level 3: 0.5 -> 0.76
- Believed solve chance, hidden, fame 2, level 4: 0.93 -> 0.82
- Believed solve chance, hidden, fame 1, level 4: 0.99 -> 0.88
- Believed solve chance, article, fame 2, level 3: 0.89 -> 0.98
- (2 smaller belief changes are in improvement_log.json)
- Correction to its own forecasts, in words solved: +0.26 -> +0.12
- New lesson (clue_writing): Reread each clue for a second grammatical reading; when the answer is a person, make sure it cannot be read as asking for a nickname, word or quotation.
- New lesson (clue_writing): Check every descriptive adjective is true of the answer and does not fit a more famous same-length rival better; rivals may tempt, but the clue must rule them out.
- New lesson (clue_writing): Above the plain level, do not describe an object or surname by its general appearance, use or meaning; clue it through what the story specifically reported about it.
- Dropped lesson: Above the plain level, do not pair a full dictionary definition with a news hook; use one fair route to the answer, and keep double routes for plain clues.
- Dropped lesson: Above the plain level, do not supply the answer's first name, film or team alongside their role; describe the person or thing by one action reported in the story.
- Dropped lesson: For harder slots, avoid answers from small closed sets, such as number words or familiar host cities, because the type alone plus a letter or two gives them away.

## Round 5: news of 2026-12-29

| Persona | Solved | Creator's forecast | Gave up |
|---|---|---|---|
| sports_fan | 5 | 5.6 | yes |
| entertainment_fan | 7 | 6.4 | no |
| current_affairs_fan | 7 | 5.9 | no |

Words: 0 with the answer in a headline, 8 only in an article; clue levels 1/7/0/0 (plain/story/sideways/insider); fame 0/5/3 (everyone/followers/this story only); topics sports 2, entertainment 2, current_affairs 3, other 1

**Diagnosis.** Solves were 5, 7 and 7, still slightly easy. Readers got the UN chief, the Congress MP, the Kiwi bowler, the Nepal venue and the tabla-partner instrument with few or no crossing letters, since role, country or setting pointed to one famous candidate. Real difficulty came from the comedian, the market CEO and the composer, whose names must come from the story. COUNTER for the CEO suggests that clue's market wording distracted from the surname wanted. The misses were otherwise fair.

**What the creator changed**

- Believed solve chance, hidden, fame 2, level 2: 0.52 -> 0.74
- Believed solve chance, hidden, fame 1, level 3: 0.84 -> 0.65
- Believed solve chance, hidden, fame 1, level 1: 0.97 -> 0.82
- Believed solve chance, hidden, fame 1, level 4: 0.88 -> 0.78
- Believed solve chance, hidden, fame 1, level 2: 0.64 -> 0.55
- Believed solve chance, hidden, fame 2, level 4: 0.82 -> 0.89
- (1 smaller belief changes are in improvement_log.json)
- Correction to its own forecasts, in words solved: +0.12 -> +0.17
- New lesson (word_choice): For harder slots, skip body-only answers that are the obvious holder, venue or spokesperson for the story's topic; prefer people quoted or credited whose role does not reveal their name.
- New lesson (clue_writing): When the answer is a quoted expert or executive, open with the person's role and put the reported remark second, so topic jargon does not suggest an ordinary word as the answer.
- Dropped lesson: For insider slots, prefer names or terms found only in the article body that cannot be recalled from general knowledge or completed from a famous partner's name.
- Dropped lesson: Above the plain level, do not describe an object or surname by its general appearance, use or meaning; clue it through what the story specifically reported about it.
