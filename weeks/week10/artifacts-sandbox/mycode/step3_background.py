# Step 3 — Background tasks
# "Start the dev server." With only run_command, the agent waits for a
# command that never finishes: it is stopped after 5 seconds.
# With run_background, the server starts detached, the agent gets a task
# id back at once, and it reads the log to see when the server is ready.
from agent import run_agent
from background import TASKS, kill_task, run_background, task_output
from tools import LOOK, reset_workspace, run_command

SYSTEM = """You are mycode, a coding agent working on a small data project.
Use the tools to do the user's task. Be brief."""

TOOLS = LOOK + [run_command, run_background, task_output, kill_task]


def run(task):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    answer = run_agent(messages, TOOLS)

    for task_id in list(TASKS):    # the session ends: stop what we started
        kill_task(task_id)
    return answer


if __name__ == "__main__":
    reset_workspace()      # start from a clean copy of the project
    print(run("Start the dev server (devserver.py) and tell me when it is ready."))
