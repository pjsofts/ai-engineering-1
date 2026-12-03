"""Every step the page can show: title, example input, diagram and data views.

A diagram node lights up when the function in `fn` runs. Extra rules pick
between nodes for the same function:
    "in":     the function that called it directly      {"fn": "chat", "in": "promote"}
    "within": a function anywhere above it              {"fn": "chat", "within": "run_session"}
    "arg":    one of its own arguments                  {"fn": "consolidate", "arg": ["subject", "revenue"]}
    "under":  an argument of a function above it        {"fn": "chat", "under": ["consolidate", "subject", "revenue"]}
The first node whose rules fit wins, so the specific ones come first.

Positions are grid units (x to the right, y down). Edges are
(from, to, decided_by, label); decided_by is "code" or "model".

`views` maps a function name to how its result is drawn in the Data panel.
"""
import ast
from pathlib import Path

CODE = Path(__file__).parent / "memory"

MODULES = [
    ("Capture · during a session", ["step0_stateless", "step1_transcripts", "step2_notes",
                                    "step3_salience", "step4_injected"]),
    ("Consolidate · dreaming, between sessions", ["step5_dream_correct", "step6_dream_wiki",
                                                  "step7_many_writers"]),
]

WRITES = {"memory_create", "memory_str_replace", "memory_delete"}


def node(id, label, kind, x, y, fn=None, **match):
    return {"id": id, "label": label, "kind": kind, "x": x, "y": y, "match": {"fn": fn or id, **match}}


def code(id, label, x, y, **kw):
    return node(id, label, "code", x, y, **kw)


def agent(id, label, x, y, **kw):
    return node(id, label, "agent", x, y, **kw)


def dream(id, label, x, y, **kw):
    return node(id, label, "dream", x, y, **kw)


def store(id, label, x, y, **kw):
    return node(id, label, "store", x, y, **kw)


def llm(id, label, x, y, **kw):
    return node(id, label, "llm", x, y, fn="chat", **kw)


def tool(fn, x, y, id=None, **kw):
    kind = "write" if fn in WRITES else "tool"
    return node(id or fn, f"{fn}()", kind, x, y, fn=fn, **kw)


def io(x_in, y_in, x_out, y_out):
    return [{"id": "input", "label": "Input", "kind": "io", "x": x_in, "y": y_in},
            {"id": "output", "label": "Output", "kind": "io", "x": x_out, "y": y_out}]


def tool_row(llm_id, names, y, x0, gap=1.2, suffix="", **match):
    """A row of tools under an LLM node: the model asks, the code runs and answers."""
    nodes, edges = [], []
    for i, name in enumerate(names):
        id = name + suffix
        nodes.append(tool(name, x0 + i * gap, y, id=id, **match))
        edges += [(llm_id, id, "model", "act" if i == 0 else ""), (id, llm_id, "code", "observe" if i == 0 else "")]
    return nodes, edges


def example(step):
    """The TASK at the bottom of each step file is its example input."""
    tree = ast.parse((CODE / f"{step}.py").read_text())
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and getattr(statement.targets[0], "id", "") == "TASK":
            return ast.literal_eval(statement.value)
    return ""


def session_core(x, y, tools, tool_y=None, suffix="", **match):
    """A session: the loop, its LLM, its tools, and the grader that reads the answer."""
    nodes = [
        agent("run_session", "Session: fresh chat", x, y),
        llm("chat" + suffix, "LLM: think", x + 1.55, y, within="run_session"),
        code("grade", "Grader: right or wrong?", x, y - 1.3),
    ]
    row, row_edges = tool_row("chat" + suffix, tools, tool_y if tool_y is not None else y + 1.35,
                              x + 1.55 - (len(tools) - 1) * 0.6, suffix=suffix, within="run_session", **match)
    edges = [
        ("run_session", "chat" + suffix, "code", "messages"),
        ("run_session", "grade", "code", "check"),
        ("grade", "chat" + suffix, "code", "the grade: learn?"),
    ] + row_edges
    return nodes + row, edges


def memories(x, y, tools, label="memories/ · layer 1", **match):
    """The memory folder: every memory tool goes through real_path()."""
    return ([store("memories", label, x, y, fn="real_path", **match)],
            [(t, "memories", "code", "") for t in tools] + [("memories", t, "code", "") for t in tools])


def transcripts(x, y, tools):
    return ([store("transcripts", "transcripts/ · layer 0", x, y, fn="load")],
            [(t, "transcripts", "code", "") for t in tools] + [("transcripts", t, "code", "") for t in tools])


SESSION_VIEWS = {"run_session": "session", "open_home": "disk", "memory_create": "memory",
                 "memory_str_replace": "memory", "memory_delete": "memory",
                 "search_transcripts": "search", "read_transcript": "search"}

# ---------------------------------------------------------------- the diagrams

S0, S0E = session_core(1.4, 1.2, ["run_sql"])
S1, S1E = session_core(1.4, 1.2, ["run_sql", "search_transcripts", "read_transcript"])
T1, T1E = transcripts(3.55, 3.75, ["search_transcripts", "read_transcript"])
MEMORY_TOOLS = ["run_sql", "memory_view", "memory_create", "memory_str_replace"]
S2, S2E = session_core(1.4, 1.2, MEMORY_TOOLS)
M2, M2E = memories(3.55, 3.75, MEMORY_TOOLS[1:])
S4, S4E = session_core(1.4, 1.2, ["run_sql", "memory_view"])
M4, M4E = memories(3.55, 3.75, ["memory_view"])

S5, S5E = session_core(1.4, 0.2, ["run_sql", "memory_view"], tool_y=1.45)
DREAM5_TOOLS = ["memory_view", "search_transcripts", "read_transcript", "memory_str_replace"]
D5, D5E = tool_row("llm_dream", DREAM5_TOOLS, 4.05, 1.45, suffix="_d")
M5, M5E = memories(4.75, 2.75, ["memory_view", "memory_str_replace_d"])

DREAM6_TOOLS = ["list_transcripts", "read_transcript", "search_transcripts", "memory_create", "memory_str_replace"]
D6, D6E = tool_row("llm_dream", DREAM6_TOOLS, 3.75, 0.5, gap=1.25, suffix="_d")
S6_TOOLS, S6_TOOL_EDGES = tool_row("chat", ["memory_view", "run_sql"], 1.4, 4.85, suffix="_s", within="run_session")

STEPS = {
    "step0_stateless": {
        "title": "0 · The agent that forgets",
        "decides": "nothing survives a session",
        "summary": "Five sessions, five questions about one shop database. After each answer a grader says "
                   "right or wrong and gives the right number. The next session starts with an empty chat.",
        "hint": "Watch the Sessions card: the same two mistakes, five times. The transcripts are saved, "
                "but this agent can't read them.",
        "nodes": io(0, 1.2, 4.4, -0.1) + S0 + [
            store("new_transcript", "transcripts/ · saved, unread", 0, 2.55),
        ],
        "edges": [
            ("input", "run_session", "code", "1 line = 1 session"),
            ("run_session", "new_transcript", "code", "save"),
            ("run_session", "output", "code", "score"),
        ] + S0E,
        "views": SESSION_VIEWS,
    },
    "step1_transcripts": {
        "title": "1 · Transcripts: layer 0",
        "decides": "search the raw log",
        "summary": "Every session is saved word for word, and the agent can search and read old ones. "
                   "It finds session 1's mistake and works out why. Then every session digs it up again.",
        "hint": "4 of 5 right. Now look at the tokens column: each session pays to re-read the logs.",
        "nodes": io(0, 1.2, 4.4, -0.1) + S1 + T1,
        "edges": [
            ("input", "run_session", "code", "1 line = 1 session"),
            ("run_session", "output", "code", "score"),
        ] + S1E + T1E,
        "views": SESSION_VIEWS,
    },
    "step2_notes": {
        "title": "2 · Notes: memory as prediction",
        "decides": "the model, about the future",
        "summary": "A memory folder and four memory tools. The prompt says what memory is FOR, not how to "
                   "use it. After WRONG, the agent closes a learning loop and writes a tested rule.",
        "hint": "Session 1, after the grade: failure → theory → test → rule, with how it knows. "
                "Sessions 2-5 read the rule first.",
        "nodes": io(0, 1.2, 4.4, -0.1) + S2 + M2,
        "edges": [
            ("input", "run_session", "code", "1 line = 1 session"),
            ("run_session", "output", "code", "score"),
        ] + S2E + M2E,
        "views": SESSION_VIEWS,
    },
    "step3_salience": {
        "title": "3 · What is worth keeping?",
        "decides": "judgment, not rules",
        "summary": "Two agents, three sessions each. The archivist follows fixed rules: log every query and "
                   "every grade. The curator gets step 2's guide. Same tools, same questions.",
        "hint": "When both finish, compare the two treemaps: a pile of logs vs one file of tested rules.",
        "nodes": io(0, 1.2, 0, 3.75) + S2 + M2 + [
            code("memory_stats", "Measure the folder", 1.4, 3.75),
        ],
        "edges": [
            ("input", "run_session", "code", "1 line = 1 session"),
            ("run_session", "memory_stats", "code", "after 3 sessions"),
            ("memory_stats", "run_session", "code", "next agent"),
            ("memory_stats", "output", "code", "compare"),
        ] + S2E + M2E,
        "views": {**SESSION_VIEWS, "memory_stats": "stats"},
    },
    "step4_injected": {
        "title": "4 · Injected memory: layer 3",
        "decides": "a budget: 20 lines",
        "summary": "MEMORY.md goes straight into the system prompt: no tool call needed. Two disks, one "
                   "question. The bloated index is a 33-line log; the budget cuts it at line 20.",
        "hint": "The Index card: the line about test accounts is line 27, so the first agent never sees it.",
        "nodes": io(0, 1.2, 4.4, -0.1) + S4 + M4 + [
            store("load_index", "MEMORY.md · injected", 0, -0.1),
        ],
        "edges": [
            ("input", "load_index", "code", "a new session"),
            ("load_index", "run_session", "code", "→ system prompt"),
            ("run_session", "load_index", "code", "next disk"),
            ("run_session", "output", "code", "compare"),
        ] + S4E + M4E,
        "views": {**SESSION_VIEWS, "load_index": "index"},
    },
    "step5_dream_correct": {
        "title": "5 · Dreaming I: correct",
        "decides": "the transcripts are the truth",
        "summary": "Four sessions already happened. In session 4 the user said QA moved to @qa.shopco.io. "
                   "The note never heard. No grader: a session trusts it, a dream fixes it, a session retries.",
        "hint": "Watch the Diff card: the dream rewrites one line, and cites session-04.",
        "nodes": io(0, 0.2, 0, 2.75) + S5 + M5 + [
            dream("dream_correct", "Dream: check every note", 0, 4.05),
            llm("llm_dream", "LLM: dreaming", 1.45, 2.75, within="dream_correct"),
            code("diff", "Diff: before → after", 3.1, 2.75),
            store("transcripts", "transcripts/ · layer 0", 3.25, 5.2, fn="load"),
        ] + D5,
        "edges": [
            ("input", "run_session", "code", "Nov revenue?"),
            ("run_session", "dream_correct", "code", "between sessions"),
            ("dream_correct", "llm_dream", "code", "offline"),
            ("dream_correct", "diff", "code", "what changed"),
            ("dream_correct", "run_session", "code", "ask again"),
            ("run_session", "output", "code", "before / after"),
            ("search_transcripts_d", "transcripts", "code", ""), ("transcripts", "search_transcripts_d", "code", ""),
            ("read_transcript_d", "transcripts", "code", ""), ("transcripts", "read_transcript_d", "code", ""),
        ] + S5E + D5E + M5E,
        "views": {**SESSION_VIEWS, "diff": "diff"},
    },
    "step6_dream_wiki": {
        "title": "6 · Dreaming II: a wiki",
        "decides": "a map you can walk",
        "summary": "Six sessions of transcripts, no notes. A dream writes one page per subject, linked with "
                   "[[name]]. lint() finds links to pages nobody wrote; a second dream fills them in.",
        "hint": "The Wiki card: two red links after pass 1. After pass 2, the map is whole. Then a session uses it.",
        "nodes": io(0, 0.3, 7.6, 0.3) + [
            dream("dream_wiki", "Dream 1: build pages", 1.4, 0.3),
            code("lint", "lint(): check the links", 3.0, 0.3),
            dream("fill_gaps", "Dream 2: fill the gaps", 3.0, 2.15),
            agent("run_session", "Session: fresh chat", 4.6, 0.3),
            llm("chat", "LLM: think", 6.0, 0.3, within="run_session"),
            code("grade", "Grader: right or wrong?", 6.0, -0.95),
        ] + S6_TOOLS + [
            llm("llm_dream", "LLM: dreaming", 1.4, 2.15),     # any chat() outside a session
        ] + D6,
        "edges": [
            ("input", "dream_wiki", "code", ""),
            ("dream_wiki", "llm_dream", "code", "offline"),
            ("dream_wiki", "lint", "code", ""),
            ("lint", "fill_gaps", "code", "broken links"),
            ("fill_gaps", "llm_dream", "code", ""),
            ("fill_gaps", "lint", "code", "again"),
            ("lint", "run_session", "code", "use it"),
            ("run_session", "chat", "code", "messages"),
            ("run_session", "grade", "code", "check"),
            ("run_session", "output", "code", ""),
        ] + S6_TOOL_EDGES + D6E,
        "views": {**SESSION_VIEWS, "lint": "wiki"},
    },
    "step7_many_writers": {
        "title": "7 · Dreaming III: many writers",
        "decides": "one writer per page",
        "summary": "Three dream workers in parallel, one subject each, the same six transcripts. First they "
                   "share one page (read, think, write back), then each owns a page. Then: promote to MEMORY.md.",
        "hint": "The Writers card: all three read an empty page. The Definitions card: what survived.",
        "nodes": io(0, 1.3, 6.0, 3.3) + [
            dream("w_revenue", "Worker: revenue", 1.45, 0.05, fn="consolidate", arg=["subject", "revenue"]),
            dream("w_customers", "Worker: customers", 1.45, 1.3, fn="consolidate", arg=["subject", "customers"]),
            dream("w_reporting", "Worker: reporting", 1.45, 2.55, fn="consolidate", arg=["subject", "reporting"]),
            llm("llm_revenue", "LLM · own context", 2.95, 0.05, under=["consolidate", "subject", "revenue"]),
            llm("llm_customers", "LLM · own context", 2.95, 1.3, under=["consolidate", "subject", "customers"]),
            llm("llm_reporting", "LLM · own context", 2.95, 2.55, under=["consolidate", "subject", "reporting"]),
            code("count_survivors", "Count: what survived?", 4.5, 1.3),
            dream("promote", "Promote: write the index", 4.5, 3.3),
            llm("llm_promote", "LLM: dreaming", 3.0, 3.85, within="promote"),
            store("load_index", "MEMORY.md · layer 3", 6.0, 2.1),
        ],
        "edges": [
            ("input", "w_revenue", "code", "in parallel"),
            ("input", "w_customers", "code", ""),
            ("input", "w_reporting", "code", ""),
            ("w_revenue", "llm_revenue", "code", "read → think"),
            ("w_customers", "llm_customers", "code", ""),
            ("w_reporting", "llm_reporting", "code", ""),
            ("w_revenue", "count_survivors", "code", "write"),
            ("w_customers", "count_survivors", "code", ""),
            ("w_reporting", "count_survivors", "code", ""),
            ("count_survivors", "w_revenue", "code", "again: own pages"),
            ("count_survivors", "w_customers", "code", ""),
            ("count_survivors", "w_reporting", "code", ""),
            ("count_survivors", "promote", "code", ""),
            ("promote", "llm_promote", "code", "pages"),
            ("promote", "load_index", "code", "MEMORY.md"),
            ("load_index", "output", "code", ""),
        ],
        "views": {"open_home": "disk", "consolidate": "worker", "count_survivors": "facts", "load_index": "index"},
        "enter_views": {"consolidate": "worker_start"},
    },
}

for _name, _step in STEPS.items():
    _step["example"] = example(_name)
