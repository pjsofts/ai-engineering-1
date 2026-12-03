# Step 2 — Memory notes: layer 1
# Now the agent has a memory folder and the four memory tools. The prompt says
# what memory is FOR, not how to use it. No rules about files or formats.
#
# Watch session 1, after the grader says WRONG. The agent closes a learning loop:
#   record the failure → form a theory → TEST it with SQL → write the rule,
#   with how it knows the rule is true.
# A note is a prediction: "a future session will need this". Sessions 2-5 read
# the rule first, and get it right in a few calls.
import home
from notes import MEMORY_TOOLS
from sessions import ANALYST, questions, report, run_session
from shop import run_sql

MEMORY_GUIDE = """
You have a memory folder, /memories. It is the only thing that survives this
session: the next session starts with an empty conversation and the same folder.
Keep in it what a future you would need and could not get back from the database."""

SYSTEM = ANALYST + MEMORY_GUIDE

TOOLS = [run_sql] + MEMORY_TOOLS


def run(task):
    home.open_home("notes")
    sessions = [run_session(question, SYSTEM, TOOLS) for question in questions(task)]
    return report(sessions)


TASK = """What was our total revenue in October 2026?
How many paying customers did we have in October 2026?
What was the average order value in October 2026?
Which country brought in the most revenue in October 2026?
What was our revenue from Germany in October 2026?"""

if __name__ == "__main__":
    print(run(TASK))
