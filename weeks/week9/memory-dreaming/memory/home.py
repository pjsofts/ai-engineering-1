# home.py — the agent's disk. The only thing that outlives a session.
#
#   home/<name>/transcripts/   layer 0: every session, word for word
#   home/<name>/memories/      layers 1-3: what the model sees as /memories
#
# open_home(name, seed) starts from a clean disk, or from a copy of seeds/<seed>/
# (the state "after a few sessions", so a step can start in the middle of a story).
import shutil
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE / "home"
SEEDS = HERE / "seeds"

here = ROOT / "agent"          # the disk in use right now


def open_home(name="agent", seed=None):
    global here
    here = ROOT / name
    shutil.rmtree(here, ignore_errors=True)
    if seed:
        shutil.copytree(SEEDS / seed, here)
    for folder in (transcripts(), memories()):
        folder.mkdir(parents=True, exist_ok=True)
    return here


def transcripts():
    return here / "transcripts"


def memories():
    return here / "memories"
