# Step 1 — Artifacts
# One new tool: write_artifact. The chart is saved to a file in a known
# folder, and the agent answers with a short message and a link.
# The terminal gets one line. The browser gets the chart.
from agent import run_agent
from artifacts import write_artifact
from tools import LOOK, reset_workspace

SYSTEM = """You are mycode, a coding agent working on a small data project.
When the user asks for something to LOOK at (a chart, a page, a report),
save it with write_artifact and answer with the link and one sentence.
Never paste the chart's code into your answer."""


def run(task):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    return run_agent(messages, LOOK + [write_artifact])


if __name__ == "__main__":
    reset_workspace()      # start from a clean copy of the project
    print(run("Make a bar chart of our weekly signups from data/signups.csv."))
