# Step 1 — Transcripts: layer 0
# Every session is saved, word for word, and the agent gets tools to search
# the old ones. The grader's "the expected answer was $459.00" is in there now.
#
# It works: the agent finds the old mistake and works out why. But a transcript
# is raw. It holds the answer, not the lesson, so EVERY session digs through
# the logs and re-derives the same rules. Watch the tokens.
import home
from sessions import ANALYST, questions, report, run_session
from shop import run_sql
from transcripts import read_transcript, search_transcripts

SYSTEM = ANALYST + """
Every earlier session was saved. You can search them (search_transcripts)
and read one (read_transcript)."""

TOOLS = [run_sql, search_transcripts, read_transcript]


def run(task):
    home.open_home("transcripts")
    sessions = [run_session(question, SYSTEM, TOOLS) for question in questions(task)]
    return report(sessions)


TASK = """What was our total revenue in October 2026?
How many paying customers did we have in October 2026?
What was the average order value in October 2026?
Which country brought in the most revenue in October 2026?
What was our revenue from Germany in October 2026?"""

if __name__ == "__main__":
    print(run(TASK))
