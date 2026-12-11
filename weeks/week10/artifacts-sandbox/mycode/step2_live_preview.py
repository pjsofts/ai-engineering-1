# Step 2 — The live preview
# Start the preview server in the background, then have a conversation:
# a chart first, then two changes. Each change rewrites the same file,
# and the open page in your browser reloads by itself.
from agent import run_agent
from artifacts import write_artifact
from preview import start_preview
from tools import LOOK, reset_workspace

SYSTEM = """You are mycode, a coding agent working on a small data project.
Save anything visual with write_artifact as ONE html page: the user is
watching it in a live preview. To change it, write the WHOLE page again
with the SAME name. Answer in one short sentence."""

TWEAKS = [                         # what you ask while watching the page
    "Make the bars blue.",
    "Write the number on top of each bar.",
]


def run(task):
    print(start_preview())         # a thread: it serves pages while we work

    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task},
    ]
    answer = run_agent(messages, LOOK + [write_artifact])

    for tweak in TWEAKS:           # the same conversation, one change at a time
        messages.append({"role": "user", "content": tweak})
        answer = run_agent(messages, LOOK + [write_artifact])

    return answer


if __name__ == "__main__":
    reset_workspace()      # start from a clean copy of the project
    print(run("Make a bar chart of our weekly signups from data/signups.csv."))
    input("Open the link in your browser. Press Enter to stop the server. ")
