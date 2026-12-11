# Week 10 · Artifacts, Preview & Sandbox: live visualizer + slides

*See it run, safely.* Six small steps of plain Python, no framework: an agent
that saves what it makes as artifacts, shows them in a live preview that
reloads itself, runs servers in the background, and runs model-written code
in a sandbox the operating system enforces.

Pick a step, press **Enter**, and watch it run: the diagram lights up each
function, the code view highlights the line that is running, and the **Data**
panel shows the conversation the model sees, what lands in the terminal, the
artifact, the live preview, the background tasks, the sandbox attacks, the
code-mode program and its cost.

The code in `mycode/` is plain Python with no tracing in it. Every step also
runs on its own:

```bash
cd mycode && python step4_sandbox.py
```

## Run it

Requires Python 3.10+ on **Linux or macOS** (on Windows, use WSL). The memory
limit in the sandbox is only enforced on Linux.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt                      # openai, python-dotenv
cp .env.example .env          # only needed for Live mode
python server.py              # → http://127.0.0.1:8780
```

The slides are served by the same server at **http://127.0.0.1:8780/slides/**
(or open `slides/index.html` directly). `←` `→` to move, `F` fullscreen, `PDF` to print.
Slides marked **▶ Demo · Step N** are where you switch to the visualizer.

Ports: the visualizer is on **8780**, and step 2 starts the real preview
server on **4610**. The preview card in step 2 is an iframe of that server,
so the reload you see is the real reload script at work.

## Replay vs Live

- **Replay** (default) needs no key and no network. The model's replies are
  scripted for the example inputs, but **the tools run for real**: artifacts
  are written and served, the dev server really starts and is really killed,
  and the sandbox really kills the attacks. Other inputs ask you to switch to Live.
- **Live** calls `MODEL` from `.env` (any OpenAI-compatible endpoint).

The agent works in `mycode/workspace/`, a fresh copy of `mycode/sample_project/`
made before every run. `mycode/outside/fake_id_rsa` is a fake secret *outside*
the project, for the sandbox attack in step 4.

## The steps

| | File | Shows | Try |
|---|---|---|---|
| 0 | `step0_wall_of_text.py` | the problem: a chart as 1,698 characters of SVG | read the terminal card |
| 1 | `step1_artifacts.py` | `write_artifact`: a file and a link | 106 characters in the terminal |
| 2 | `step2_live_preview.py` | the preview server + reload script | bars turn blue, then get numbers |
| 3 | `step3_background.py` | `run_background`, `task_output`, `kill_task` | run_command hangs 5 s first |
| 4 | `step4_sandbox.py` | attack the sandbox (no model) | 5 stopped, 2 get through |
| 5 | `step5_code_mode.py` | tool chain vs one program | 45k vs 8k chars; the chain counts wrong |

Shared code:

```
mycode/
  llm.py          chat(): the only code that talks to the model
  agent.py        run_agent(): the week 1 loop, unchanged
  tools.py        list_files, read_file, run_command; the workspace
  artifacts.py    write_artifact (step 1)
  preview.py      the preview server and its reload script (step 2)
  background.py   run_background, task_output, kill_task (step 3)
  sandbox.py      run_sandboxed: OS limits, a clean env, a wall clock (step 4)
  code_mode.py    run_code: one program in the sandbox (step 5)
  sample_project/ the signups data and a pretend dev server
  outside/        a fake secret, outside the project (step 4)
catalog.py   titles, example inputs and the diagram of each step
replay.py    scripted model replies for Replay mode
server.py    runs a step under sys.settrace and streams events (SSE)
ui/          the visualizer page
slides/      the slides
```

You can edit the files in `mycode/` while the server is running. Each run reloads them.

## On stage

Same keys as the earlier weeks: `Enter` run, `S` step mode, `Space` next,
`↑` `↓` change step, `-` `=` speed, `1` `2` `3` layout, `[` `]` code file,
`D` Data / Trace panel, `L` hide it, `T` theme, `?` help.

Good live moments:
- Step 0, then step 1: the terminal card goes from 1,698 characters to 106.
- Step 2 on **Slow**: watch the preview card. Nobody presses reload.
- Step 2, Exercise 2: in `preview.py`, set Content-Length *before* adding the
  script, and run again. The page loads but never reloads. No error anywhere.
- Step 3: run_command hangs for 5 seconds, the error says "use run_background", the agent does.
  (Replay scripts this mistake. In Live, gpt-4o-mini usually picks run_background
  first because of its docstring. Remove run_background from TOOLS to see the hang live.)
- Step 4: let the class guess which attacks get through before you run it.
  Then type your own attack into the Input box (it is added as an 8th).
- Step 5: the cost card at the end, then the numbers. The tool chain's answer in
  Replay is a real gpt-4o-mini answer (recorded): week 8 social "35", the log has 202.

Note: the "Use the internet" attack needs a network. Offline, it fails for the
wrong reason and shows as "stopped".
