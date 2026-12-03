# Agent memory: live visualizer + slides

*Memory is a prediction.* A deep dive after Week 9, built on Anthropic's research
post [The components of agent memory](https://www.anthropic.com/research/components-of-agent-memory)
(Nov 2026). Eight small steps of plain Python, no framework: transcripts, notes,
an injected index, a wiki, and **dreaming**, the offline pass that keeps them true.
The agent is a data analyst that answers questions about one tiny shop database.
It stays the same all lesson. **What's on disk is the protagonist.**

```
  layer 3  Injected index   MEMORY.md, in every system prompt     ▲ smaller, more refined,
  layer 2  Wiki             pages + [[links]], built by dreams    │ easier to reach,
  layer 1  Notes            files written with the memory tool    │ costlier when wrong
  layer 0  Transcripts      every session, append-only: the truth │
           in a session: capture  ·  between sessions: dreaming (correct, build, fill gaps, promote)
```

Pick a step, press **Enter**, and watch it run. The diagram lights up each
function, and the code view highlights the line that is running. The **Data**
panel shows every session's grade and token cost, the agent's disk, transcript
reads, the injected index and the line where the budget cuts it, a dream's diff,
the wiki as a graph, and parallel writers and what survived them. The **Scoreboard**
compares every step you've run.

Every step also runs on its own:

```bash
cd memory && python step2_notes.py
```

## Run it

Requires Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt                      # openai, python-dotenv
cp .env.example .env          # only needed for Live mode
python server.py              # → http://127.0.0.1:8774
```

The slides are served by the same server at **http://127.0.0.1:8774/slides/**
(or open `slides/index.html` directly). `←` `→` to move, `F` fullscreen, `PDF` to print.
Slides marked **▶ Demo · Step N** are where you switch to the visualizer.

## Replay vs Live

- **Replay** (default) needs no key and no network. The model's replies are
  scripted for the example inputs, but **everything else runs for real**: the
  SQL runs on the database, memory files are written, transcripts are saved and
  searched, the wiki is linted, and the three parallel writers really overwrite
  each other. Final answers are computed from the SQL that ran. Other inputs
  ask you to switch to Live.
- **Live** calls `MODEL` from `.env` (any OpenAI-compatible endpoint). The tools,
  grading and disk behave the same; the model's choices will differ. That's the
  point of the exercises: does *your* model close the learning loop? Does its
  dream find session-04?

Each run starts from a clean disk in `memory/home/<name>/`. Steps 4-7 start in the
middle of a story, from a copy of `memory/seeds/<step>/` (earlier transcripts and notes).

## The steps

| | File | The idea | Watch for |
|---|---|---|---|
| 0 | `step0_stateless.py` | no memory | 1 of 5, and that one was luck |
| 1 | `step1_transcripts.py` | layer 0: search the raw log | 4 of 5, ~22k tokens: every session re-derives the rules |
| 2 | `step2_notes.py` | layer 1: a note is a prediction | session 1's learning loop; 4 of 5, ~13.5k tokens |
| 3 | `step3_salience.py` | what memory is FOR, not how | archivist 8 files, 1 of 3 · curator 1 file, 2 of 3 |
| 4 | `step4_injected.py` | layer 3: an index under a budget | the bloated index is cut at line 20; the rule is on line 27 |
| 5 | `step5_dream_correct.py` | dreaming: correct against transcripts | $615 ✘ → the diff cites session-04 → $315 ✔ |
| 6 | `step6_dream_wiki.py` | dreaming: a wiki, then fill gaps | 2 red links after pass 1, 0 after pass 2 |
| 7 | `step7_many_writers.py` | one writer per page, then promote | shared page 4 of 12 · own pages 12 of 12 |

Shared code:

```
memory/
  llm.py          chat(): the only code that talks to the model
  agent.py        run_agent(): the week 1 loop, unchanged all lesson
  shop.py         the database, run_sql, and the grader (three planted traps)
  home.py         the agent's disk: open_home(name, seed)
  sessions.py     run_session(): one fresh chat per question, graded or not
  transcripts.py  layer 0: Transcript, list / read / search_transcripts
  notes.py        layer 1: the memory tool (view, create, str_replace, delete)
  wiki.py         layer 2: lint(): pages, links, broken links, orphans
  injected.py     layer 3: load_index() under a line and character budget
  dreaming.py     dream_correct, dream_wiki, fill_gaps, snapshot / diff
  seeds/          the disks steps 4-7 start from
catalog.py   titles, example inputs and the diagram of each step
replay.py    scripted model replies for Replay mode
server.py    runs a step under sys.settrace and streams events (SSE)
ui/          the visualizer page
slides/      the slides
```

You can edit the files in `memory/` while the server is running. Each run
reloads them. Try `MAX_LINES = 40` in `injected.py` and watch the ✂ line move in
step 4 (then run it Live: does the model use line 27 now?), or give `MAX_HITS` in
`transcripts.py` a smaller number and watch step 1 struggle.

## On stage

Same keys as the other weeks: `Enter` run, `S` step mode, `Space` next,
`↑` `↓` change step, `-` `=` speed, `1` `2` `3` layout, `[` `]` code file,
`D` Data / Trace panel, `L` hide it, `T` theme, `?` help.

Good live moments:
- Step 0, then 1, then 2: the ✔ ✘ tiles, then the Scoreboard. Same score for 1 and 2, ~40% fewer tokens.
- Step 2, session 1 after WRONG: the agent's thoughts in the Trace (theory → test → rule), then the note in the Disk card.
- Step 3: the two treemaps, side by side, at the same scale.
- Step 4: the red ✂ line in the bloated index.
- Step 5 on Normal: the Diff card, red line out, green line in, with `session-04` in it.
- Step 6 on Slow: the wiki graph with two dashed red ghost pages, then whole.
- Step 7: the Writers card (all three read “empty”) and the struck-through definitions.

The ideas and the article's numbers are Anthropic's; the code, the scenario and
"our run" numbers are this lesson's.
