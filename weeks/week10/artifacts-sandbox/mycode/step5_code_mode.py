# Step 5 — Code mode
# The same question, asked of two agents:
#   1. Tool chain: it can only read files. Every file goes into the
#      conversation, and the model counts the rows in its head.
#   2. Code mode:  it writes ONE program. The sandbox runs it, and only
#      the printed answer comes back. Then it draws a chart.
# Then we compare what each one cost.
import json

from agent import run_agent
from artifacts import write_artifact
from code_mode import run_code
from tools import LOOK, list_files, reset_workspace

TOOL_CHAIN_PROMPT = """You are mycode, a coding agent working on a small data project.
Answer the user's question about the data. Be brief."""

CODE_MODE_PROMPT = TOOL_CHAIN_PROMPT + """
Don't read data files one by one: write ONE Python program with run_code
that reads them all and prints the answer. Then save a chart of the
answer with write_artifact."""


def run(question):
    chain = tool_chain(question)        # 1. read every file
    code = code_mode(question)          # 2. write one program

    return (f"{cost('Tool chain', chain)}\n"
            f"{cost('Code mode', code)}\n\n"
            f"{code[-1]['content']}")


def tool_chain(question):
    messages = [
        {"role": "system", "content": TOOL_CHAIN_PROMPT},
        {"role": "user", "content": question},
    ]
    run_agent(messages, LOOK)
    return messages                     # the whole conversation, to measure it


def code_mode(question):
    messages = [
        {"role": "system", "content": CODE_MODE_PROMPT},
        {"role": "user", "content": question},
    ]
    run_agent(messages, [list_files, run_code, write_artifact])
    return messages


def cost(name, messages):
    """How many model calls, and how much text we sent to the model.
    Every call sends the WHOLE conversation so far, again."""
    calls = [i for i, message in enumerate(messages) if message["role"] == "assistant"]
    sent = sum(len(json.dumps(messages[:i])) for i in calls)
    return f"{name}: {len(calls)} model calls, {sent:,} characters sent"


if __name__ == "__main__":
    reset_workspace()      # start from a clean copy of the project
    print(run("Which signup source grew fastest over the 8 weeks? Show the "
              "weekly totals per source. The signup log is in data/log/."))
