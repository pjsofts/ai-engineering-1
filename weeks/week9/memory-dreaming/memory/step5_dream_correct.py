# Step 5 — Dreaming I: correct memory against the transcripts
# Four sessions already happened (seeds/step5). The notes say test accounts
# use @example.test emails. In session 4, the user mentioned in passing that
# QA moved to @qa.shopco.io in November. The agent was busy answering, and
# never updated the note.
#
# In production nobody grades you. So:
#   1. a session asks for November revenue: it trusts the stale note, and is wrong
#   2. a dream runs between sessions: notes vs transcripts, the evidence wins
#   3. the same question in a fresh session: right
import home
from dreaming import dream_correct
from notes import MEMORY_TOOLS
from sessions import ANALYST, report, run_session
from shop import run_sql
from step2_notes import MEMORY_GUIDE

SYSTEM = ANALYST + MEMORY_GUIDE

TOOLS = [run_sql] + MEMORY_TOOLS


def run(task):
    home.open_home("agent", seed="step5")
    before = run_session(task, SYSTEM, TOOLS, graded=False)   # nobody tells it it's wrong
    changes = dream_correct()                                  # offline, between sessions
    after = run_session(task, SYSTEM, TOOLS, graded=False)
    return f"{report([before, after])}\n\nWhat the dream changed:\n{changes}"


TASK = "What was our total revenue in November 2026?"

if __name__ == "__main__":
    print(run(TASK))
