# tools.py — the agent's eyes, for one small data project.
#
# The model sees each function's name, parameters and docstring, nothing else.
#
#   look:  list_files  read_file      (safe: they change nothing)
#   run:   run_command                (weeks 3 and 5: waits until it finishes)
#
# The new tools this week live in their own files:
#   artifacts.py   write_artifact     (step 1)
#   preview.py     start_preview      (step 2)
#   background.py  run_background ... (step 3)
#   sandbox.py     run_sandboxed      (step 4)
#   code_mode.py   run_code           (step 5)
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
WORKSPACE = HERE / "workspace"          # the only folder the agent works in
SAMPLE = HERE / "sample_project"        # a clean copy, to start again
TIMEOUT = 5                             # seconds, for run_command


def list_files() -> str:
    """List every file in the project."""
    paths = [path.relative_to(WORKSPACE).as_posix() for path in project_files()]
    return "\n".join(paths)


def read_file(path: str) -> str:
    """Read one file of the project."""
    try:
        return inside_workspace(path).read_text()
    except FileNotFoundError:
        return f"Error: file not found: {path}"


def run_command(command: str) -> str:
    """Run a shell command in the project and wait until it finishes."""
    process = subprocess.Popen(
        this_python(command),
        shell=True, cwd=WORKSPACE, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        start_new_session=True,         # its own process group
    )
    try:
        output, _ = process.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)      # stop it, and its children
        return (f"Error: still running after {TIMEOUT} seconds, so it was stopped. "
                f"A server never finishes: start it with run_background instead.")
    return f"exit {process.returncode}\n{output.strip()[-2000:]}"


# ---- helpers (not tools) -----------------------------------------------------

def this_python(command):
    """In a command, "python" means the Python that is running this code."""
    return command.replace("python ", f"{sys.executable} ", 1)


def project_files():
    return sorted(path for path in WORKSPACE.rglob("*")
                  if path.is_file() and ".mycode" not in path.parts)


def inside_workspace(path):
    """Turn a path from the model into a real path. Refuse anything outside the project."""
    full_path = (WORKSPACE / path).resolve()
    if not full_path.is_relative_to(WORKSPACE.resolve()):
        raise PermissionError(f"{path} is outside the project")
    return full_path


def reset_workspace():
    """Start every run from the same clean project."""
    shutil.rmtree(WORKSPACE, ignore_errors=True)
    shutil.copytree(SAMPLE, WORKSPACE)


LOOK = [list_files, read_file]
