# transcripts.py — layer 0: every session, word for word, append only.
#
# The ground truth. Nothing here is a summary or an opinion: it is what was
# said and what the tools returned. It is also raw and long, so the agent can
# only SEARCH it, never read all of it.
#
#   new_transcript()          a list that also saves each message to session-NN.jsonl
#   list_transcripts()        tool: which sessions exist
#   read_transcript(session)  tool: one session, as readable lines
#   search_transcripts(query) tool: matching lines from every session
import json

import home

MAX_HITS = 8


class Transcript(list):
    """A list of messages that also writes each new message to a file."""

    def __init__(self, path):
        super().__init__()
        self.path = path

    def append(self, message):
        super().append(message)                    # in memory, for the loop
        with open(self.path, "a") as file:         # and on disk, right away
            file.write(json.dumps(message) + "\n")


def new_transcript():
    number = len(list(home.transcripts().glob("session-*.jsonl"))) + 1
    return Transcript(home.transcripts() / f"session-{number:02}.jsonl")


def list_transcripts() -> str:
    """List every earlier session, with the question it started with."""
    lines = []
    for path in sorted(home.transcripts().glob("session-*.jsonl")):
        first = next((m for m in load(path) if m["role"] == "user"), {})
        lines.append(f"{path.stem}: {first.get('content', '')[:90]}")
    return "\n".join(lines) or "(no sessions yet)"


def read_transcript(session: str) -> str:
    """Read one earlier session, e.g. session="session-02"."""
    path = home.transcripts() / f"{session}.jsonl"
    if not path.exists():
        return f"No transcript called {session}."
    return "\n".join(as_lines(load(path)))


def search_transcripts(query: str) -> str:
    """Search every earlier session for lines with these words. Best matches first."""
    words = [w for w in query.lower().split() if len(w) > 2]
    hits = []
    for path in sorted(home.transcripts().glob("session-*.jsonl")):
        for line in as_lines(load(path)):
            score = sum(word in line.lower() for word in words)
            if score:
                hits.append((score, f"{path.stem} · {line}"))
    hits.sort(key=lambda hit: -hit[0])                 # stable: ties keep their order
    return "\n".join(line for _, line in hits[:MAX_HITS]) or "No matches."


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def as_lines(messages):
    """One readable line per message. The system prompt is left out: it's not news."""
    lines = []
    for m in messages:
        if m["role"] == "system":
            continue
        text = (m.get("content") or "").replace("\n", " ⏎ ")
        calls = [f"{c['function']['name']}({c['function']['arguments']})"
                 for c in m.get("tool_calls") or []]
        lines.append(f"{m['role']}: {text} {' '.join(calls)}".strip()[:400])
    return lines
