# sandbox.py — run code that a model wrote, without trusting it.
#
# run_command (tools.py) only had a timeout. That stops "runs forever", but not
# "uses 30 GB of memory", "fills the disk", or "prints your API key".
# A sandbox closes those doors with limits the OPERATING SYSTEM enforces.
# The model can't talk its way past the kernel.
#
#   1. resource limits   CPU time, memory, file size       (set_limits)
#   2. a clean env       no API keys or secrets inside     (SAFE_ENV)
#   3. a start folder    the command runs in the project   (cwd=)
#   4. a wall clock      kill the whole process group      (WALL_SECONDS)
#
# Linux. (On macOS the memory limit is not enforced. On Windows, use WSL.)
import os
import resource
import signal
import subprocess

from tools import WORKSPACE

CPU_SECONDS = 2                  # seconds of real work on the CPU
MEMORY = 512 * 1024 * 1024       # 512 MB
FILE_SIZE = 16 * 1024 * 1024     # 16 MB, the biggest file it may write
WALL_SECONDS = 5                 # seconds on the clock, even when sleeping

# Only these variables. Nothing from YOUR environment (like OPENAI_API_KEY) gets in.
SAFE_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8"}

LIMIT_SIGNALS = {signal.SIGXCPU: "the CPU limit", signal.SIGXFSZ: "the file-size limit"}


def set_limits():
    """Runs in the new process, just before the command starts."""
    # CPU: a warning signal after CPU_SECONDS, a hard kill one second later
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 1))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE, FILE_SIZE))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))      # no crash-dump files


def run_sandboxed(command):
    process = subprocess.Popen(
        command, shell=True, text=True,
        cwd=WORKSPACE,                   # 3. it starts in the project folder
        env=SAFE_ENV,                    # 2. no secrets
        preexec_fn=set_limits,           # 1. OS limits
        start_new_session=True,          # its own process group
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    try:
        output, _ = process.communicate(timeout=WALL_SECONDS)
    except subprocess.TimeoutExpired:    # 4. the wall clock
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return f"Killed: still running after {WALL_SECONDS} seconds."

    output = output.strip()[-2000:] or "(no output)"
    return f"{exit_reason(process.returncode)}\n{output}"


def exit_reason(code):
    """Was it killed by the OS? Then say which signal, and which limit sent it."""
    if code < 0:
        number = -code             # Python's way: -24 means "killed by signal 24"
    elif code > 128:
        number = code - 128        # the shell's way: 152 means "killed by signal 24"
    else:
        return f"exit {code}"
    name = signal.Signals(number).name
    return f"Killed by {name}: {LIMIT_SIGNALS.get(number, 'a signal')}."
