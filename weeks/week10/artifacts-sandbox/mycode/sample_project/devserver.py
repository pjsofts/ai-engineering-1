# devserver.py — a pretend dev server. Like a real one, it never exits by itself:
# it starts up, then keeps printing a log line for every request.
# (It stops after 2 minutes, so a demo never leaves it running.)
import time

print("Starting dev server...", flush=True)
time.sleep(1.5)
print("Ready: listening on http://localhost:8000", flush=True)

for second in range(120):
    time.sleep(1)
    print(f"GET /  200  ({second + 1}s)", flush=True)
