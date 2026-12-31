# run_all.py - Plays the whole game without a window and checks the rules. Start: python tests/run_all.py
# Every test runs in its own temporary folder, a few at the same time, so your savegame is never touched.
# Not started by this file, for looking and measuring (first argument is always the folder of the game):
#   film_*.py   strips of pictures of every move    bot.py   a simple player that fights
#   speed.py    milliseconds per picture
import concurrent.futures
import hashlib
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
SAVE = os.path.join(GAME, "savegame.json")
ARGS = {"test_ranged": (["dps"], ["moves"], ["rules"]), "test_main": (["real"], ["test"])}


def run(job):
    name, args = job
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            p = subprocess.run([sys.executable, os.path.join(HERE, name + ".py"), GAME, *args], cwd=folder,
                               capture_output=True, text=True, errors="replace", timeout=180)
        except subprocess.TimeoutExpired:
            return name, args, False, "took too long"
    bad = [line for line in p.stdout.splitlines() if "FAIL" in line or "CLIPPED" in line]
    if p.returncode:
        bad += p.stderr.splitlines()[-6:]
    return name, args, not bad and p.returncode == 0, "\n".join(bad)


def save_print():
    return hashlib.md5(open(SAVE, "rb").read()).hexdigest() if os.path.exists(SAVE) else None


if __name__ == "__main__":
    before = save_print()
    tests  = sorted(f[:-3] for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    jobs   = [(name, args) for name in tests for args in ARGS.get(name, ([],))]
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as pool:
        for name, args, good, text in pool.map(run, jobs):
            failed += not good
            print("ok  " if good else "FAIL", name, *args, "\n" + text if text else "")
    if save_print() != before:
        failed += 1
        print("FAIL the savegame was changed")
    print("Everything works" if not failed else f"{failed} failed")
    sys.exit(bool(failed))
