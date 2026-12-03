"""Runs a step of the agent-memory lesson and streams what it does to the browser.

The code in memory/ stays plain Python. This server watches it run with
sys.settrace: every function call, every line and every model call becomes an
event, sent to the page over Server-Sent Events. A few results (each session's
grade and tokens, the memory folder, transcript searches, the injected index,
a dream's diff, the wiki's links, the definitions that survived) are also sent
as "views" for the Data panel. Nothing in this file is shown to the audience.

    python server.py            # then open http://127.0.0.1:8774
"""
import builtins
import importlib
import json
import os
import queue
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).parent
CODE = ROOT / "memory"
UI = ROOT / "ui"
sys.path.insert(0, str(CODE))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

try:
    import llm  # noqa: E402  (patched below, before any step imports it)
except Exception:  # no API key: replay still works
    os.environ["OPENAI_API_KEY"] = "missing"
    import llm  # noqa: E402
HAS_KEY = os.environ.get("OPENAI_API_KEY") != "missing"

import catalog  # noqa: E402
import replay  # noqa: E402

PORT = int(os.environ.get("PORT", 8774))
SPEEDS = {  # seconds to pause: per traced line, per replayed model call
    "slow": (0.35, 1.8),
    "normal": (0.12, 1.0),
    "fast": (0.0, 0.3),
}
SLOW_REPEATS = 3          # a line that runs more often than this is fast-forwarded
RELOAD = ["home", "shop", "transcripts", "notes", "injected", "wiki", "agent", "sessions",
          "dreaming", "step2_notes"]  # reloaded each run, in this order: live edits show up
TEXT_LIMIT = 4000
MODEL_CALLS = ("chat",)


class StopRun(Exception):
    pass


# ---------------------------------------------------------------- showing values

def short(value, limit=TEXT_LIMIT):
    if isinstance(value, llm.Reply):
        value = value.text or "→ " + ", ".join(call.name for call in value.tool_calls)
    if isinstance(value, llm.ToolCall):
        value = f"{value.name}({json.dumps(value.args, ensure_ascii=False)})"
    if isinstance(value, dict) and value.get("role") == "assistant":
        calls = [c["function"]["name"] for c in value.get("tool_calls") or []]
        value = "→ " + ", ".join(calls) if calls else value.get("content") or ""
    if isinstance(value, list) and value and all(isinstance(m, dict) and "role" in m for m in value):
        value = f"{len(value)} messages"
    text = value if isinstance(value, str) else repr(value)
    return text if len(text) <= limit else text[:limit] + " …"


def show_reply(reply):
    if isinstance(reply, llm.Reply):
        calls = [f"{call.name}({', '.join(f'{k}={v!r}' for k, v in call.args.items())})"
                 for call in reply.tool_calls]
        return {"text": reply.text, "tool_calls": calls}
    return {"text": str(reply), "tool_calls": []}


def show_messages(messages):
    shown = []
    for message in messages:
        item = {"role": message.get("role"), "content": short(message.get("content") or "")}
        if message.get("tool_calls"):
            item["tool_calls"] = [f"{c['function']['name']}({c['function']['arguments']})"
                                  for c in message["tool_calls"]]
        shown.append(item)
    return shown


def tokens(value):
    """About 4 characters per token, the usual rule of thumb."""
    return len(json.dumps(value)) // 4


def name_of(value):
    return getattr(value, "name", value)


def disk():
    """The agent's disk right now: its memory files and its transcripts."""
    home = sys.modules["home"]
    memories = sorted(p for p in home.memories().rglob("*") if p.is_file()) if home.memories().exists() else []
    sessions = sorted(home.transcripts().glob("*.jsonl")) if home.transcripts().exists() else []
    return {
        "home": home.here.name,
        "files": [{"path": str(p.relative_to(home.memories())), "chars": len(p.read_text())} for p in memories],
        "transcripts": [{"name": p.stem, "messages": len(p.read_text().splitlines())} for p in sessions],
    }


def said(answer):
    found = re.findall(r"ANSWER:\s*(.+)", answer or "")
    return found[-1].strip() if found else short(answer, 80)


def make_view(run, kind, fn, args, value, failed):
    """The data the page draws for one function call."""
    home = sys.modules["home"]
    if kind == "worker_start":
        path = home.memories() / args["page"]
        return {"kind": "worker", "status": "reading", "subject": args["subject"], "page": args["page"],
                "home": home.here.name, "chars": len(path.read_text()) if path.exists() else 0}
    if failed:
        return None
    if kind == "session":
        view = {"kind": "session", "home": home.here.name, "name": value.name, "question": value.question,
                "answer": said(value.answer), "expected": value.expected, "correct": value.correct,
                "graded": args.get("graded", True) is not False,
                "tokens": run.session_tokens, "calls": run.session_calls}
        run.session_tokens = run.session_calls = 0
        return view
    if kind == "memory":
        path = args.get("path", "")
        target = home.memories() / path.strip().removeprefix("/memories").lstrip("/")
        return {"kind": "memory", **disk(), "action": fn, "path": path, "result": short(value, 200),
                "content": target.read_text() if target.is_file() else "",
                "new": args.get("content") or args.get("new") or ""}
    if kind == "disk":
        return {"kind": "memory", **disk(), "action": "", "path": "", "result": "", "content": "", "new": ""}
    if kind == "search":
        return {"kind": "search", "home": home.here.name, "tool": fn,
                "query": args.get("query") or args.get("session") or "", "result": str(value),
                "chars": len(str(value))}
    if kind == "index":
        injected = sys.modules["injected"]
        path = home.memories() / "MEMORY.md"
        lines = path.read_text().splitlines() if path.exists() else []
        kept = 0 if str(value).startswith("(no MEMORY") else len(str(value).splitlines())
        return {"kind": "index", "home": home.here.name, "kept": lines[:kept], "cut": lines[kept:],
                "max_lines": injected.MAX_LINES, "max_chars": injected.MAX_CHARS,
                "chars": len(str(value)) if kept else 0}
    if kind == "diff":
        return {"kind": "diff", "home": home.here.name, "text": str(value)}
    if kind == "wiki":
        return {"kind": "wiki", "pages": value.pages, "broken": value.broken,
                "orphans": value.orphans, "summary": value.summary()}
    if kind == "facts":
        facts = sys.modules[run.name].FACTS
        return {"kind": "facts", "home": home.here.name,
                "facts": [{"text": f, "survived": bool(ok)} for f, ok in zip(facts, value)]}
    if kind == "stats":
        return {"kind": "treemap", "home": home.here.name,
                "files": [{"path": name, "chars": size} for name, size in value]}
    if kind == "worker":
        return {"kind": "worker", "status": "wrote", "subject": args["subject"], "page": args["page"],
                "home": home.here.name, "chars": len(str(value).strip()) + 1}
    return None


# ---------------------------------------------------------------- one run

class Run:
    def __init__(self, name, task, mode, step, speed):
        self.name = name
        self.task = task
        self.graph = catalog.STEPS[name]
        self.views = self.graph.get("views", {})
        self.enter_views = self.graph.get("enter_views", {})
        self.nodes = {node["id"]: node for node in self.graph["nodes"]}
        self.edges = {(a, b): by for a, b, by, _ in self.graph["edges"]}
        self.replay = replay.Replay(name) if mode == "replay" else None
        self.step = step
        self.set_speed(speed)
        self.events = queue.Queue()
        self.gate = threading.Event()
        self.answer = None            # what the person typed into the input() dialog
        self.answered = threading.Event()
        self.module = None
        self.stopped = False
        self.lock = threading.RLock()
        self.local = threading.local()
        self.main_ident = None
        self.main_stack = []
        self.scope_ids = count(1)
        self.scopes = {"root": {"frontier": {"input"}, "failed": set(), "wave": []}}
        self.threads = {}
        self.line_runs = {}
        self.session_tokens = 0       # tokens sent by the session that is running now
        self.session_calls = 0
        self.started = time.time()

    # ---- plumbing ------------------------------------------------------------

    def set_speed(self, speed):
        self.speed = speed if speed in SPEEDS else "normal"
        self.line_delay, self.llm_delay = SPEEDS[self.speed]

    def emit(self, event):
        event["t"] = round(time.time() - self.started, 3)
        self.events.put(event)

    def thread(self):
        ident = threading.get_ident()
        with self.lock:
            return self.threads.setdefault(ident, len(self.threads))

    def stack(self):
        if not hasattr(self.local, "stack"):
            # A worker thread (step 6's investigators) starts inside the main
            # thread's current call, so edges and "within" rules still work.
            inherit = threading.get_ident() != self.main_ident
            self.local.stack = list(self.main_stack) if inherit else []
            self.local.base = len(self.local.stack)
            if not inherit:
                self.main_stack = self.local.stack
        return self.local.stack

    def check(self):
        if self.stopped:
            raise StopRun()

    def wait(self, seconds):
        waited = 0.0
        while waited < seconds:
            time.sleep(0.05)
            waited += 0.05
            self.check()

    def ask_person(self, prompt=""):
        """Stands in for input(): the page shows a dialog and sends the answer back."""
        node = self.current_node()
        self.answered.clear()
        self.emit({"type": "ask", "prompt": str(prompt), "node": node})
        while not self.answered.wait(0.1):
            self.check()
        self.emit({"type": "answered", "answer": self.answer})
        return self.answer

    # ---- graph bookkeeping ---------------------------------------------------

    def match(self, fn, stack, args):
        """The first node for this function whose rules fit the call and its stack."""
        caller = stack[-1]["fn"] if stack else None
        above = {entry["fn"] for entry in stack}
        for node in self.graph["nodes"]:
            rule = node.get("match", {})
            if rule.get("fn") != fn:
                continue
            if "in" in rule and rule["in"] != caller:
                continue
            if "within" in rule and rule["within"] not in above:
                continue
            if "prompt" in rule:
                messages = args.get("messages") or [{}]
                if rule["prompt"] not in str(messages[0].get("content", "")):
                    continue
            if "arg" in rule:
                key, wanted = rule["arg"]
                if name_of(args.get(key)) != wanted:
                    continue
            if "under" in rule:
                above_fn, key, wanted = rule["under"]
                if not any(e["fn"] == above_fn and name_of(e["args"].get(key)) == wanted for e in stack):
                    continue
            return node["id"]
        return None

    def parent(self, stack):
        for entry in reversed(stack):
            if entry["node"]:
                return entry
        return None

    def light(self, source, target):
        if (source, target) in self.edges:
            self.emit({"type": "edge", "from": source, "to": target, "by": self.edges[(source, target)]})

    def is_call(self, node):
        return self.nodes[node]["kind"] == "llm"

    def enter(self, fn, args, shown):
        self.check()
        if fn == "run_session":                    # a session's cost starts now, not at the last dream
            self.session_tokens = self.session_calls = 0
        stack = self.stack()
        node = self.match(fn, stack, args)
        entry = {"fn": fn, "node": node, "scope": None, "args": args}
        if node:
            with self.lock:
                # Which edge brought us here? A sibling that just finished, else
                # the same sources as the sibling before us, else the parent node.
                parent = self.parent(stack)
                scope = self.scopes.get(parent["scope"] if parent else "root", self.scopes["root"])
                sources = [s for s in scope["frontier"] if (s, node) in self.edges]
                if node in scope["failed"] and (node, node) in self.edges:
                    sources.append(node)          # a restart after a crash
                    scope["failed"].discard(node)
                if sources:
                    scope["frontier"] -= set(sources)
                    scope["wave"] = sources
                else:
                    sources = [s for s in scope["wave"] if (s, node) in self.edges]
                if not sources and parent and (parent["node"], node) in self.edges:
                    sources = [parent["node"]]
                for source in sources:
                    self.light(source, node)
                entry["scope"] = next(self.scope_ids)
                self.scopes[entry["scope"]] = {"frontier": set(), "failed": set(), "wave": []}
            self.emit({"type": "enter", "node": node, "fn": fn, "args": shown, "thread": self.thread()})
        if fn in self.enter_views:
            view = make_view(self, self.enter_views[fn], fn, args, None, False)
            if view:
                self.emit({"type": "view", **view})
        stack.append(entry)
        if node and self.step:
            self.emit({"type": "paused", "node": node})
            self.gate.clear()
            while not self.gate.wait(0.2):
                self.check()
            self.emit({"type": "resumed", "node": node})

    def exit(self, value, failed=False):
        stack = self.stack()
        if len(stack) <= getattr(self.local, "base", 0):
            return
        entry = stack.pop()
        node = entry["node"]
        if entry["fn"] in self.views:
            view = make_view(self, self.views[entry["fn"]], entry["fn"], entry["args"], value, failed)
            if view:
                self.emit({"type": "view", **view})
        if node:
            with self.lock:
                own = self.scopes.pop(entry["scope"], {"frontier": set()})
                for child in own["frontier"]:  # a model call handing its result back up
                    if self.is_call(child):
                        self.light(child, node)
                parent = self.parent(stack)
                scope = self.scopes.get(parent["scope"] if parent else "root", self.scopes["root"])
                if failed:
                    scope["failed"].add(node)  # a crashed node hands nothing on
                else:
                    scope["frontier"].add(node)
                    if parent and not self.is_call(node):
                        self.light(node, parent["node"])
            self.emit({"type": "exit", "node": node, "value": short(value, 600),
                       "failed": failed, "thread": self.thread()})
        if len(stack) <= getattr(self.local, "base", 0):
            self.emit({"type": "idle", "thread": self.thread()})

    def current_node(self):
        entry = self.parent(self.stack())
        return entry["node"] if entry else None

    # ---- sys.settrace hooks --------------------------------------------------

    def tracer(self, frame, event, arg):
        if event != "call":
            return None
        code = frame.f_code
        if not code.co_filename.startswith(str(CODE)) or code.co_filename.endswith("llm.py"):
            return None
        if code.co_name == "<module>":
            return None
        if code.co_name.startswith("<"):  # generator expressions and lambdas: lines only
            return self.lines_only
        names = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
        args, shown = {}, {}
        for name in names:
            value = frame.f_locals.get(name)
            args[name] = value
            if name != "self":
                shown[name] = short(value, 300)
        self.enter(code.co_qualname, args, shown)
        return self.local_tracer

    def local_tracer(self, frame, event, arg):
        if event == "line":
            self.local.raised = None           # still running: any exception was caught
            self.on_line(frame)
        elif event == "exception":
            self.local.raised = arg[1]
        elif event == "return":
            raised, self.local.raised = getattr(self.local, "raised", None), None
            self.emit({"type": "ret", "file": Path(frame.f_code.co_filename).name, "thread": self.thread()})
            if raised is not None:             # the exception leaves this function: it failed
                self.exit(f"{type(raised).__name__}: {raised}", failed=True)
            else:
                self.exit(arg)
        return self.local_tracer

    def lines_only(self, frame, event, arg):
        if event == "line":
            self.on_line(frame)
        return self.lines_only

    def on_line(self, frame):
        file, line = Path(frame.f_code.co_filename).name, frame.f_lineno
        thread = self.thread()
        if getattr(self.local, "last_line", None) == (file, line):
            return  # a loop spinning on one line: show it once
        self.local.last_line = (file, line)
        self.emit({"type": "line", "file": file, "line": line, "thread": thread})
        runs = self.line_runs[(file, line)] = self.line_runs.get((file, line), 0) + 1
        if self.line_delay and runs <= SLOW_REPEATS:  # loops: slow the first rounds, then fast-forward
            time.sleep(self.line_delay)
        self.check()

    # ---- what each session costs ---------------------------------------------

    def count_tokens(self, messages):
        """Every model call resends the whole conversation: that is what a session costs."""
        with self.lock:
            self.session_tokens += tokens(messages)
            self.session_calls += 1

    # ---- the run itself ------------------------------------------------------

    def load_step(self):
        for name in RELOAD:  # reloading picks up live edits to the code
            importlib.reload(importlib.import_module(name))
        return importlib.reload(importlib.import_module(self.name))

    def execute(self):
        self.main_ident = threading.get_ident()
        self.emit({"type": "start", "workflow": self.name, "mode": "replay" if self.replay else "live"})
        self.emit({"type": "enter", "node": "input", "fn": "input", "args": {"task": short(self.task, 300)}, "thread": 0})
        self.emit({"type": "exit", "node": "input", "value": short(self.task, 600), "thread": 0})
        real_input = builtins.input
        try:
            self.module = self.load_step()
            builtins.input = self.ask_person
            threading.settrace(self.tracer)
            sys.settrace(self.tracer)
            try:
                result = self.module.run(self.task)
            finally:
                sys.settrace(None)
                threading.settrace(None)
                builtins.input = real_input
            for source in self.scopes["root"]["frontier"]:
                self.light(source, "output")
            self.emit({"type": "enter", "node": "output", "fn": "output", "args": {}, "thread": 0})
            self.emit({"type": "exit", "node": "output", "value": short(result, 600), "thread": 0})
            self.emit({"type": "done", "result": short(result)})
        except StopRun:
            self.emit({"type": "stopped"})
        except BaseException as error:
            frames = [f for f in traceback.extract_tb(error.__traceback__) if f.filename.startswith(str(CODE))]
            where = frames[-1] if frames else None
            self.emit({"type": "error", "message": f"{type(error).__name__}: {error}",
                       "file": Path(where.filename).name if where else None,
                       "line": where.lineno if where else None,
                       "trace": traceback.format_exc()})
        self.emit({"type": "end"})


CURRENT = None
CURRENT_LOCK = threading.Lock()


# ---------------------------------------------------------------- model calls

def instrument(kind):
    """Wrap a model call in llm.py so each call shows up in the page,
    and is answered without the network in Replay mode."""
    real = getattr(llm, kind)

    def wrapper(*args, **kwargs):
        run = CURRENT
        if run is None:
            return real(*args, **kwargs)
        messages = args[0] if args else kwargs["messages"]
        tools = list(args[1] if len(args) > 1 else kwargs.get("tools", ()))
        json_mode = kwargs.get("json_mode", False)
        request = {"messages": show_messages(messages), "tools": [t.__name__ for t in tools]}

        run.enter(kind, {"messages": messages}, {})
        result, failed = None, False
        try:
            node = run.current_node()
            run.count_tokens(messages)
            run.emit({"type": "llm_start", "kind": kind, "node": node, "request": request, "thread": run.thread()})
            began = time.time()
            if run.replay:
                run.wait(run.llm_delay)
                result = run.replay.chat(messages, tools, json_mode)
            else:
                result = real(*args, **kwargs)
            run.check()
            run.emit({"type": "llm_end", "kind": kind, "node": node, "reply": show_reply(result),
                      "seconds": round(time.time() - began, 2), "thread": run.thread()})
            return result
        except BaseException:
            failed = True
            raise
        finally:
            run.exit(result, failed)

    wrapper.__name__ = kind
    return wrapper


for _kind in MODEL_CALLS:
    setattr(llm, _kind, instrument(_kind))


# ---------------------------------------------------------------- the page's API

def step_files(name):
    """The step file, every memory/ file it imports (directly or not), then llm.py."""
    order, todo = [], [name]
    while todo:
        module = todo.pop(0)
        if module in order or not (CODE / f"{module}.py").exists():
            continue
        order.append(module)
        source = (CODE / f"{module}.py").read_text()
        todo += [a or b for a, b in re.findall(r"^(?:from (\w+) import|import (\w+))", source, re.MULTILINE)]
    order = [m for m in order if m != "llm"] + ["llm"]
    return {f"{m}.py": (CODE / f"{m}.py").read_text() for m in order}


def describe():
    steps = []
    for module, names in catalog.MODULES:
        for name in names:
            meta = dict(catalog.STEPS[name])
            meta["edges"] = [{"from": a, "to": b, "by": by, "label": label} for a, b, by, label in meta["edges"]]
            meta.pop("views", None)
            meta.pop("enter_views", None)
            steps.append({"name": name, "module": module, **meta, "files": step_files(name)})
    return {"workflows": steps, "has_key": HAS_KEY, "model": llm.MODEL,
            "base_url": os.environ.get("OPENAI_BASE_URL", "api.openai.com")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        query = {key: values[-1] for key, values in parse_qs(url.query).items()}
        if url.path == "/api/workflows":
            return self.send(200, json.dumps(describe(), ensure_ascii=False))
        if url.path == "/api/run":
            return self.stream(query)
        if url.path == "/api/control":
            return self.control(query)
        if url.path == "/slides":
            self.send_response(301)
            self.send_header("Location", "/slides/")
            self.end_headers()
            return
        if url.path.startswith("/slides/"):
            return self.slides(url.path[len("/slides/"):] or "index.html")
        files = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
        if url.path in files:
            path = UI / files[url.path]
            kind = {"html": "text/html", "js": "text/javascript", "css": "text/css"}[path.suffix[1:]]
            return self.send(200, path.read_bytes(), f"{kind}; charset=utf-8")
        self.send(404, "not found", "text/plain")

    def slides(self, name):
        folder = (ROOT / "slides").resolve()
        path = (folder / name).resolve()
        if folder not in path.parents or not path.is_file():
            return self.send(404, "not found", "text/plain")
        kinds = {".html": "text/html; charset=utf-8", ".png": "image/png", ".woff2": "font/woff2"}
        self.send(200, path.read_bytes(), kinds.get(path.suffix, "application/octet-stream"))

    def control(self, query):
        run = CURRENT
        action = query.get("action")
        if run:
            if action == "next":
                run.gate.set()
            elif action == "stop":
                run.stopped = True
            elif action == "step":
                run.step = query.get("value") == "1"
                if not run.step:
                    run.gate.set()
            elif action == "speed":
                run.set_speed(query.get("value"))
            elif action == "answer":
                run.answer = query.get("value", "")
                run.answered.set()
        self.send(200, json.dumps({"ok": True, "running": run is not None}))

    def stream(self, query):
        global CURRENT
        name = query.get("workflow")
        if name not in catalog.STEPS:
            return self.send(400, "unknown step", "text/plain")
        run = Run(name, query.get("task") or catalog.STEPS[name]["example"],
                  query.get("mode", "replay"), query.get("step") == "1", query.get("speed", "normal"))
        with CURRENT_LOCK:
            if CURRENT:
                CURRENT.stopped = True
                time.sleep(0.3)
            CURRENT = run

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        def work():
            global CURRENT
            try:
                run.execute()
            finally:
                if CURRENT is run:
                    CURRENT = None

        threading.Thread(target=work, daemon=True).start()
        try:
            while True:
                try:
                    event = run.events.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n".encode())
                self.wfile.flush()
                if event["type"] == "end":
                    break
        except (BrokenPipeError, ConnectionResetError):
            run.stopped = True


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.daemon_threads = True
    print(f"Agent memory → http://127.0.0.1:{PORT}   (slides: /slides/)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
