# Step 0 — The agent that forgets
# Five sessions, five questions about the same shop database. After each answer
# a grader says right or wrong, and gives the right number. The agent says
# "thanks"... and the next session starts with an empty conversation.
#
# Nothing survives a session, so the same two mistakes happen again and again:
# refunded orders counted as revenue, and test accounts counted as customers.
import home
from sessions import ANALYST, questions, report, run_session
from shop import run_sql

TOOLS = [run_sql]


def run(task):
    home.open_home("stateless")                      # an empty disk
    sessions = [run_session(question, ANALYST, TOOLS) for question in questions(task)]
    return report(sessions)


TASK = """What was our total revenue in October 2026?
How many paying customers did we have in October 2026?
What was the average order value in October 2026?
Which country brought in the most revenue in October 2026?
What was our revenue from Germany in October 2026?"""

if __name__ == "__main__":
    print(run(TASK))
