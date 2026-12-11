"""Every step the page can show: title, example input, diagram and data views.

A diagram node lights up when the function in `fn` runs. Two extra rules
pick between nodes for the same function:
    "in":     the function that called it directly   ({"fn": "kill_task", "in": "run"})
    "within": a function anywhere above it           ({"fn": "chat", "within": "code_mode"})

Positions are grid units (x to the right, y down). Edges are
(from, to, decided_by, label); decided_by is "code" or "model".

`views` maps a function name to how its result is drawn in the Data panel:
terminal, artifact, preview, tasks, attack, program or cost.
"""

MODULES = [
    ("The problem", ["step0_wall_of_text"]),
    ("Show your work", ["step1_artifacts", "step2_live_preview", "step3_background"]),
    ("Contain it", ["step4_sandbox", "step5_code_mode"]),
]

CHART = "Make a bar chart of our weekly signups from data/signups.csv."


def node(id, label, kind, x, y, fn=None, **match):
    return {"id": id, "label": label, "kind": kind, "x": x, "y": y, "match": {"fn": fn or id, **match}}


def code(id, label, x, y, **kw):
    return node(id, label, "code", x, y, **kw)


def agent(id, label, x, y, **kw):
    return node(id, label, "agent", x, y, **kw)


def llm(id, label, x, y, **kw):
    return node(id, label, "llm", x, y, fn="chat", **kw)


def tool(fn, x, y, id=None, **kw):
    return node(id or fn, f"{fn}()", "tool", x, y, fn=fn, **kw)


def io(x_in, y_in, x_out, y_out):
    return [{"id": "input", "label": "Input", "kind": "io", "x": x_in, "y": y_in},
            {"id": "output", "label": "Output", "kind": "io", "x": x_out, "y": y_out}]


def tool_row(llm_id, names, y, x0, gap=1.25, suffix="", **match):
    """A row of tools under an LLM node: the model asks, the code runs and answers."""
    nodes, edges = [], []
    for i, name in enumerate(names):
        id = name + suffix
        nodes.append(tool(name, x0 + i * gap, y, id=id, **match))
        edges += [(llm_id, id, "model", "act" if i == 0 else ""), (id, llm_id, "code", "observe" if i == 0 else "")]
    return nodes, edges


LOOK_TOOLS, LOOK_EDGES = tool_row("chat", ["list_files", "read_file"], 2.35, 1.95)
ARTIFACT_TOOLS, ARTIFACT_EDGES = tool_row("chat", ["read_file", "write_artifact"], 2.35, 1.95)
TASK_TOOLS, TASK_EDGES = tool_row("chat", ["run_command", "run_background", "task_output"], 2.35, 1.35,
                                  **{"in": "run_tool"})
CHAIN_TOOLS, CHAIN_EDGES = tool_row("chat_chain", ["list_files", "read_file"], -1.2, 2.15,
                                    suffix="_chain", within="tool_chain")
CODE_TOOLS, CODE_EDGES = tool_row("chat_code", ["run_code", "write_artifact"], 3.6, 2.15,
                                  suffix="_code", within="code_mode")

STEPS = {
    "step0_wall_of_text": {
        "title": "0 · The wall of text",
        "decides": "model, text only",
        "summary": "The agent can read files and talk. Nothing else. Ask it for a chart, "
                   "and the chart arrives as text: thousands of characters of SVG in your terminal.",
        "example": CHART,
        "hint": "Look at the terminal card at the end. Can you see the chart?",
        "nodes": io(0, 1, 4.1, 1) + [
            agent("run_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.7, 1),
        ] + LOOK_TOOLS,
        "edges": [
            ("input", "run_agent", "code", ""),
            ("run_agent", "chat", "code", "messages"),
            ("run_agent", "output", "code", "a wall of SVG"),
        ] + LOOK_EDGES,
        "views": {"run": "terminal"},
    },
    "step1_artifacts": {
        "title": "1 · Artifacts",
        "decides": "a file and a link",
        "summary": "One new tool: write_artifact. The chart goes to a file in a known folder, "
                   "and the agent answers with a link. The terminal gets one line, the browser gets the chart.",
        "example": CHART,
        "hint": "Two cards: the artifact (what the browser shows) and the terminal (one short line).",
        "nodes": io(0, 1, 4.1, 1) + [
            agent("run_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.7, 1),
        ] + ARTIFACT_TOOLS,
        "edges": [
            ("input", "run_agent", "code", ""),
            ("run_agent", "chat", "code", "messages"),
            ("run_agent", "output", "code", "a link"),
        ] + ARTIFACT_EDGES,
        "views": {"write_artifact": "artifact", "run": "terminal"},
    },
    "step2_live_preview": {
        "title": "2 · The live preview",
        "decides": "the page reloads itself",
        "summary": "A tiny web server runs in a background thread. Every HTML page it serves gets a small "
                   "script that checks the file's version and reloads. Ask for a change: the page updates by itself.",
        "example": CHART,
        "hint": "Watch the preview card: the bars turn blue, then get numbers. Nobody presses reload.",
        "nodes": io(0, 1, 4.2, 1) + [
            code("start_preview", "Start preview server", 1.3, -0.35),
            agent("run_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.7, 1),
        ] + ARTIFACT_TOOLS,
        "edges": [
            ("input", "start_preview", "code", "first"),
            ("start_preview", "run_agent", "code", "a thread"),
            ("input", "run_agent", "code", ""),
            ("run_agent", "chat", "code", "messages"),
            ("run_agent", "run_agent", "code", "next change"),
            ("run_agent", "output", "code", ""),
        ] + ARTIFACT_EDGES,
        "views": {"write_artifact": "preview"},
    },
    "step3_background": {
        "title": "3 · Background tasks",
        "decides": "a task id, not a wait",
        "summary": "\"Start the dev server.\" run_command waits for it to finish, and it never does. "
                   "run_background starts it detached and answers at once with a task id. The agent reads the log.",
        "example": "Start the dev server (devserver.py) and tell me when it is ready.",
        "hint": "The first try hangs for 5 seconds and is stopped. Then the agent switches to run_background.",
        "nodes": io(0, 1, 4.3, -0.35) + [
            agent("run_agent", "Agent loop", 1.3, 1),
            llm("chat", "LLM: think", 2.75, 1),
            code("kill_task", "Clean up: kill_task", 2.75, -0.35, **{"in": "run"}),
        ] + TASK_TOOLS,
        "edges": [
            ("input", "run_agent", "code", ""),
            ("run_agent", "chat", "code", "messages"),
            ("run_agent", "kill_task", "code", "session ends"),
            ("kill_task", "output", "code", ""),
        ] + TASK_EDGES,
        "views": {"run_background": "tasks", "task_output": "tasks", "kill_task": "tasks"},
    },
    "step4_sandbox": {
        "title": "4 · Attack the sandbox",
        "decides": "the operating system",
        "summary": "No model here: we are the attacker. Seven commands try to loop, sleep, eat memory, fill the "
                   "disk, read secrets and use the network. The OS limits stop some. Not all.",
        "example": 'python3 -c "print(sum(range(10**9)))"',
        "hint": "Two attacks get through. They are the reason real agents use bubblewrap or Seatbelt.",
        "nodes": io(0, 1, 4.3, 2.3) + [
            code("attack", "attack(name, command)", 1.4, 1),
            code("run_sandboxed", "run_sandboxed()", 2.9, 1),
            code("exit_reason", "Why did it stop?", 2.9, 2.3),
        ],
        "edges": [
            ("input", "attack", "code", "7 + yours"),
            ("attack", "run_sandboxed", "code", "command"),
            ("run_sandboxed", "exit_reason", "code", "exit code"),
            ("attack", "attack", "code", "next attack"),
            ("attack", "output", "code", "report"),
        ],
        "views": {"attack": "attack"},
    },
    "step5_code_mode": {
        "title": "5 · Code mode",
        "decides": "one program, in the sandbox",
        "summary": "The same question twice. The tool chain reads 8 files into the conversation and counts "
                   "1,628 rows in its head. Code mode writes one program, the sandbox runs it, and only the answer comes back.",
        "example": "Which signup source grew fastest over the 8 weeks? Show the weekly totals per source. "
                   "The signup log is in data/log/.",
        "hint": "Compare the cost card, then the numbers. The log has 202 social signups in week 8.",
        "nodes": io(0, 1.2, 5.6, 1.2) + [
            agent("tool_chain", "Agent: tool chain", 1.3, 0),
            llm("chat_chain", "LLM", 2.75, 0, within="tool_chain"),
            agent("code_mode", "Agent: code mode", 1.3, 2.4),
            llm("chat_code", "LLM", 2.75, 2.4, within="code_mode"),
            code("cost", "Compare the cost", 4.3, 1.2),
        ] + CHAIN_TOOLS + CODE_TOOLS,
        "edges": [
            ("input", "tool_chain", "code", ""),
            ("tool_chain", "chat_chain", "code", "read-only tools"),
            ("tool_chain", "code_mode", "code", "same question"),
            ("code_mode", "chat_code", "code", "run_code"),
            ("code_mode", "cost", "code", ""),
            ("cost", "output", "code", ""),
        ] + CHAIN_EDGES + CODE_EDGES,
        "views": {"run_code": "program", "write_artifact": "artifact", "cost": "cost"},
    },
}
