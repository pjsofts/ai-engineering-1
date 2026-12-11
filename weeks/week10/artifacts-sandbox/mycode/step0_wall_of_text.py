# Step 0 — The wall of text
# The agent can read files and talk. That's all. Ask it for a chart,
# and the chart arrives as TEXT: thousands of characters of SVG,
# printed in your terminal. Nobody can read a chart like that.
from agent import run_agent
from tools import LOOK, reset_workspace

SYSTEM = """You are mycode, a coding agent working on a small data project.
Do the user's task."""


def run(task):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    answer = run_agent(messages, LOOK)
    return answer                  # this is what lands in the terminal


if __name__ == "__main__":
    reset_workspace()      # start from a clean copy of the project
    print(run("Make a bar chart of our weekly signups from data/signups.csv."))
