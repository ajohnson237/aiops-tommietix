"""Simulate the noon "ticket drop": many students reserving at once.

    python3 load/ticket_drop.py                  # 8 users for 90 seconds (stays under a 10-concurrency Lambda limit)
    python3 load/ticket_drop.py --users 20 --seconds 60

Uses only the Python standard library. Reads the API URL from Terraform output.
"""

import argparse
import collections
import json
import subprocess
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def api_url():
    out = subprocess.run(["terraform", "-chdir=infra", "output", "-raw", "api_url"], capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.startswith("http"):
        raise SystemExit("Could not read api_url from Terraform. Run from the repo root after terraform apply, or pass --url.")
    return out.stdout.strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url")
    p.add_argument("--users", type=int, default=8)
    p.add_argument("--seconds", type=int, default=90)
    args = p.parse_args()
    url = (args.url or api_url()).rstrip("/") + "/reservations"

    counts, window = collections.Counter(), collections.Counter()
    lock = threading.Lock()
    stop = time.time() + args.seconds

    def student(n):
        i = 0
        while time.time() < stop:
            i += 1
            body = json.dumps({"student_id": f"student-{n:03d}-{i}", "event_id": "winter-formal"}).encode()
            req = urllib.request.Request(url, data=body, method="POST", headers={"content-type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    code = r.status
            except urllib.error.HTTPError as e:
                code = e.code
            except Exception:
                code = "error"
            with lock:
                counts[code] += 1
                window[code] += 1

    print(f"Ticket drop: {args.users} students hammering {url} for {args.seconds}s\n")
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        for n in range(args.users):
            pool.submit(student, n)
        while time.time() < stop:
            time.sleep(5)
            with lock:
                ok, total = window.get(201, 0), sum(window.values())
                fail = total - ok
                print(f"  {time.strftime('%H:%M:%S')}  {total:4} req/5s   reserved {ok:4}   failed {fail:4}"
                      f"   {'█' * min(40, fail // 5)}")
                window.clear()

    total = sum(counts.values())
    ok = counts.get(201, 0)
    print(f"\nTotal {total}   reserved {ok}   failed {total - ok}   "
          f"({100 * (total - ok) / max(total, 1):.1f}% failed)   by status: {dict(counts)}")


if __name__ == "__main__":
    main()
