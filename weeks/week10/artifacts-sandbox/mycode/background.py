# background.py — commands that never finish by themselves.
#
# A dev server, a test watcher, a preview server: run them like a normal
# command and the agent waits forever. So we start them DETACHED: the output
# goes to a log file, and the agent gets a task id. With the id it can read
# the log later, or stop the task.
import os
import signal
import subprocess
import uuid

from tools import WORKSPACE, this_python

LOG_DIR = WORKSPACE / ".mycode" / "tasks"
TASKS = {}     # task id -> {"process": ..., "log": ..., "command": ...}


def run_background(command: str) -> str:
    """Start a command that keeps running, like a dev server, and return
    at once with a task id. Use task_output to see what it printed, and
    kill_task to stop it."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    task_id = "t_" + uuid.uuid4().hex[:6]
    log = LOG_DIR / f"{task_id}.log"

    process = subprocess.Popen(
        this_python(command),
        shell=True, cwd=WORKSPACE,
        stdout=open(log, "w"),          # the output goes to the log file
        stderr=subprocess.STDOUT,
        start_new_session=True,         # its own process group
    )
    TASKS[task_id] = {"process": process, "log": log, "command": command}
    return (f"Started {task_id}: {command}\n"
            f"Its output goes to {log.name}. Read it with task_output.")


def task_output(task_id: str) -> str:
    """Is the task still running, and what are the last lines it printed?"""
    task = TASKS.get(task_id)
    if task is None:
        return f"Error: there is no task {task_id}"
    last_lines = task["log"].read_text().splitlines()[-10:]
    return f"[{task_id}: {status(task)}]\n" + "\n".join(last_lines)


def kill_task(task_id: str) -> str:
    """Stop a task that is still running."""
    task = TASKS.get(task_id)
    if task is None or task["process"].poll() is not None:
        return f"{task_id} was not running"
    os.killpg(task["process"].pid, signal.SIGTERM)    # the command AND its children
    task["process"].wait()
    return f"Stopped {task_id}"


def status(task):
    code = task["process"].poll()            # None means: still running
    return "running" if code is None else f"finished, exit {code}"
