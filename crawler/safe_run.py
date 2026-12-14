
#!/usr/bin/env python3
"""
Donut4U safe crawler launcher.

Keeps the existing 12 topic configurations while limiting:
- Thread pools to a maximum of 2 workers.
- Outgoing HTTP request starts to one every 0.5 seconds.
"""

import concurrent.futures
import os
import runpy
import sys
import threading
import time
import urllib.request


# ---------------------------------------------------------
# Limit all ThreadPoolExecutor instances in this process.
# ---------------------------------------------------------

_original_executor = concurrent.futures.ThreadPoolExecutor


def limited_executor(
    max_workers=None,
    thread_name_prefix="",
    initializer=None,
    initargs=(),
):
    requested = max_workers or 2
    safe_workers = max(1, min(requested, 2))

    return _original_executor(
        max_workers=safe_workers,
        thread_name_prefix=thread_name_prefix,
        initializer=initializer,
        initargs=initargs,
    )


concurrent.futures.ThreadPoolExecutor = limited_executor


# ---------------------------------------------------------
# Global outgoing-request pacing.
# ---------------------------------------------------------

_original_urlopen = urllib.request.urlopen

_request_lock = threading.Lock()
_next_request_time = 0.0
REQUEST_INTERVAL_SECONDS = 0.5


def paced_urlopen(*args, **kwargs):
    global _next_request_time

    with _request_lock:
        now = time.monotonic()
        request_slot = max(now, _next_request_time)
        _next_request_time = request_slot + REQUEST_INTERVAL_SECONDS
        delay = request_slot - now

    if delay > 0:
        time.sleep(delay)

    return _original_urlopen(*args, **kwargs)


urllib.request.urlopen = paced_urlopen


# ---------------------------------------------------------
# Start the existing crawler without changing its topics.
# ---------------------------------------------------------

def main():
    crawler_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "run.py",
    )

    if not os.path.isfile(crawler_path):
        raise FileNotFoundError(
            "Cannot find the existing crawler: " + crawler_path
        )

    sys.argv[0] = crawler_path

    runpy.run_path(
        crawler_path,
        run_name="__main__",
    )


if __name__ == "__main__":
    main()
