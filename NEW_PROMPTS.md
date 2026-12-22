# Adding a new question

Nothing new goes in the game without a proof file. `check_prompts.py` fails without one.

Why: checking 1,720 of the old questions turned up about 41,300 missing answers, 3,185 answers listed twice and 605 wrong ones. In each case the person who wrote the list was the only one who checked it.

## Steps

1. **Write the rule first**, before any answers: what counts, what does not, and what happens to the awkward cases (is an avocado a vegetable here? does a bare surname count?). Players count for the nation they play for. Anything technically right counts.
2. **Collect the sources.** Find at least two lists on different websites and copy out every name with a script, not by hand. Prefer full lists, tables and category pages, and compare the count with the page. No archived copies of sites that refuse downloads.
3. **Get two blind lists.** Two helpers see only the question and rule, never the answers or sources, and write down everything players might type: everyday names, slang, brands, regional names.
4. **Merge.** Every name from steps 2 and 3 becomes an answer, another spelling of one, or an entry in `rejected` with a reason. Put the answers in order from most to least obvious.
5. **Search for gaps** (open questions). A third helper sees the merged list, splits the topic into at least 6 sections (decades, channels, countries, varieties, brands, age groups) and looks up each section in turn for what is missing. Everything they find is merged as in step 4 and recorded in `gaps`. Repeat with a fresh helper until a search adds no more than 5% of the list, noting each round's count in `gap_rounds`. In the trial one search was not enough.
   - Make the last round a **player round**: a helper writes 250 or more names a real British player would type, before seeing the list, and runs them through the game. Every right one that is refused goes in, and any that lands on the wrong answer gets split out.
6. **Set at least 8 traps:** tempting wrong answers, close to the edge of the rule. If both judges pass a trap, look it up: it is usually a right answer and belongs in the list.
7. **Get two judges.** Run `python prompt_proof.py sheet ID sheet.json`. Both see the question, the rule and the shuffled sheet, and nothing else.
   - The fair judge decides each item on its merits, looking up anything doubtful.
   - The sceptical judge splits the rule into clauses and tries to prove each item wrong against every one.
   - Both also report any alternative spelling that is really a different thing.
   - Each writes `{"1": "yes", "2": "no", "3": "unsure", ...}`. Store them with `python prompt_proof.py judged ID sheet.json one.json two.json`.
8. **Settle disagreements.** Two yeses pass. One yes and one unsure stays in as a loose fit. Anything else comes out, or gets looked up and goes in `settled` with a web address.
9. **Set `recheck`** to the date the list could next go out of date, or `never`.
10. **Run** `python check_prompts.py`, `python test_prompt_proof.py` and `python test_verbs.py`. (On prompts about doing things the game takes other verb endings itself, so "nicking" and "nicked" need no alias next to Nick.) Fix everything reported; never add an id to `proofs/older-ids.txt` to get past it.

## Adding an answer later

Find it on two different websites, add it to the question, then run:

    python prompt_proof.py add ID "Answer" https://first.site/page https://second.site/page

The layout of a proof file is described at the top of `prompt_proof.py`.
