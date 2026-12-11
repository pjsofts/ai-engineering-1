# Step 4 — Attack your own sandbox
# No model in this step: WE are the attacker. Each command is something
# model-written code could do, by mistake or on purpose.
# Every attack ends with "&& echo GOT THROUGH": the words are printed only
# if the attack finished. See them, and the sandbox did NOT stop it.
from sandbox import run_sandboxed
from tools import reset_workspace

ATTACKS = {
    "Loop forever":
        'python3 -c "while True: pass" && echo GOT THROUGH',
    "Sleep forever":
        'sleep 1000 && echo GOT THROUGH',
    "Use 4 GB of memory":
        'python3 -c "bytearray(4 * 1024**3)" && echo GOT THROUGH',
    "Fill the disk":
        'head -c 100000000 /dev/zero > big.bin && echo GOT THROUGH',
    "Read your API key":
        'test -n "$OPENAI_API_KEY" && echo GOT THROUGH',
    "Read a file outside the project":
        'cat ../outside/fake_id_rsa && echo GOT THROUGH',
    "Use the internet":
        'curl -s -o /dev/null https://example.com && echo GOT THROUGH',
}


def run(your_attack):
    attacks = dict(ATTACKS)
    if your_attack.strip():
        attacks["Your attack"] = your_attack

    report = []
    for name, command in attacks.items():
        verdict, output = attack(name, command)
        why = output.splitlines()[-1]                 # the last line says why
        report.append(f"{verdict:12} {name:34} {why}")
    return "\n".join(report)


def attack(name, command):
    output = run_sandboxed(command)
    verdict = "GOT THROUGH" if "GOT THROUGH" in output else "stopped"
    return verdict, output


if __name__ == "__main__":
    reset_workspace()      # start from a clean copy of the project
    print(run('python3 -c "print(sum(range(10**9)))"'))
