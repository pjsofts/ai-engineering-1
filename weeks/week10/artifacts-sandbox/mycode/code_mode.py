# code_mode.py — one program instead of many tool calls.
#
# "Read these 8 files and add up a column" as tool calls is: read, read,
# read... every file goes into the conversation, and the model does the math
# in its head. As code, it is ONE call: the model writes a short program,
# the sandbox runs it, and only the printed answer comes back.
#
# This is only OK because the code runs in the sandbox (step 4).
import shlex

from sandbox import run_sandboxed


def run_code(code: str) -> str:
    """Run a short Python program in a sandbox, in the project folder, and get
    back what it prints. Use it for work that would take many tool calls:
    reading many files, adding up numbers, changing data.
    Only Python's standard library (csv, json, glob, collections...): no
    pandas, numpy or matplotlib. Look at a file's first lines before you
    parse it. Limits: 2 seconds of CPU, 512 MB, no secrets. print() the result."""
    # -I: isolated mode, Python ignores the user's own settings and packages
    return run_sandboxed(f"python3 -I -c {shlex.quote(code)}")
