# Step 4 — Injected memory: layer 3
# A new session usually starts by LOOKING for memory: view the folder, open a
# file. The top layer skips that: MEMORY.md goes straight into the system
# prompt of every session. No tool call needed.
#
# Two disks, the same question, no grader:
#   bloated   the archivist's habit: MEMORY.md is a 33-line log. Past line 20,
#             the budget cuts it, and the line about test accounts is at line 27.
#   tidy      five lines: one per topic, each a link to a file with the details.
#
# Keep the top layer small. Move details down a layer and leave a link.
import home
from injected import load_index
from notes import memory_view
from sessions import ANALYST, report, run_session
from shop import run_sql

SYSTEM = ANALYST + """
Your memory index (MEMORY.md), loaded at the start of every session:
{index}
The files it links to are in /memories (memory_view)."""

TOOLS = [run_sql, memory_view]


def run(task):
    results = []
    for name in ["bloated", "tidy"]:
        home.open_home(name, seed=f"step4_{name}")     # a disk from earlier sessions
        system = SYSTEM.format(index=load_index())     # injected: already in the context
        session = run_session(task, system, TOOLS, graded=False)
        results.append(f"{name}:\n{report([session])}")
    return "\n\n".join(results)


TASK = "What was our total revenue in October 2026?"

if __name__ == "__main__":
    print(run(TASK))
