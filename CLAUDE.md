# CLAUDE.md

Engineering rules and hard constraints for this crossword engine repository.

## Core Rules

1. **Never use an LLM to generate the 9×9 grid.**  
   Grid layout must be solved deterministically via Python backtracking/CSP.

2. **Hard validation gate.**  
   Every generated puzzle must pass `python check_puzzle.py <file>` before being saved.

3. **Strict date matching.**  
   Every word's `published_date` must exactly match the puzzle's `news_date`.

4. **No manual intervention.**  
   One CLI command (e.g., `python run.py --rounds 5 --final 3`) must execute the entire 5-round learning loop and the 3-day final run.

5. **Zero answer leakage.**  
   The player agent must never receive the answer key, and its context must be strictly filtered by persona (full article text for its specialty, headlines only for everything else).
