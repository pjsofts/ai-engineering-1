# Step 3 — What is worth remembering?
# Two agents, the same three sessions, the same tools. Only the memory
# instructions differ:
#
#   the archivist   fixed rules: log every query and every grade, never edit
#   the curator     step 2's guide: what memory is FOR, judgment left to the model
#
# The archivist remembers everything and learns nothing: a pile of query logs
# holds the answers, not the rules. The curator keeps one small file of tested
# rules. Compare the two memory folders when the run ends.
import home
from notes import MEMORY_TOOLS, memory_stats
from sessions import ANALYST, questions, report, run_session
from shop import run_sql
from step2_notes import MEMORY_GUIDE

ARCHIVIST = ANALYST + """
MEMORY RULES. Follow them exactly:
1. At the start, read every file in /memories/log/.
2. After every run_sql call, save the query and its result to a new file
   /memories/log/<number>.md.
3. Save every grade you receive to a new file in /memories/log/.
4. Never edit or delete a file."""

CURATOR = ANALYST + MEMORY_GUIDE

TOOLS = [run_sql] + MEMORY_TOOLS


def run(task):
    results = []
    for name, system in [("archivist", ARCHIVIST), ("curator", CURATOR)]:
        home.open_home(name)
        sessions = [run_session(question, system, TOOLS) for question in questions(task)]
        files = memory_stats()
        chars = sum(size for _, size in files)
        results.append(f"{name}: {len(files)} files, {chars:,} characters\n{report(sessions)}")
    return "\n\n".join(results)


TASK = """What was our total revenue in October 2026?
How many paying customers did we have in October 2026?
What was the average order value in October 2026?"""

if __name__ == "__main__":
    print(run(TASK))
