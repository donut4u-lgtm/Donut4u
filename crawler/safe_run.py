
#!/usr/bin/env python3
"""
Donut4U safe crawler launcher.

Safety:
- Keeps all 12 topic configurations and existing source logic.
- Limits thread pools to 2 workers.
- Identifies the crawler honestly.
- Checks robots.txt before requesting a site.
- Blocks disallowed requests.
- Fails closed when robots.txt cannot be verified.
- Applies global and per-host pacing.
- Respects crawl-delay and request-rate when present.
- Limits enrichment candidates to reduce unnecessary requests.
"""

import concurrent.futures
import os
import runpy
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser


BOT_UA = (
    "Donut4U-Crawler/1.0 "
    "(+https://github.com/donut4u-lgtm/Donut4u)"
)

MAX_WORKERS = 2
GLOBAL_REQUEST_INTERVAL = 0.5
DEFAULT_HOST_INTERVAL = 1.0
ROBOTS_TIMEOUT = 10

# Runtime candidate limits:
# 10 original candidates + 5 additional candidates per topic.
MAX_CANDIDATES_PER_TOPIC = 10
MAX_EXTRA_PER_TOPIC = 5

_original_executor = concurrent.futures.ThreadPoolExecutor
_original_urlopen = urllib.request.urlopen


def limited_executor(
    max_workers=None,
    thread_name_prefix="",
    initializer=None,
    initargs=(),
):
    requested = max_workers or MAX_WORKERS
    safe_workers = max(1, min(requested, MAX_WORKERS))

    return _original_executor(
        max_workers=safe_workers,
        thread_name_prefix=thread_name_prefix,
        initializer=initializer,
        initargs=initargs,
    )


concurrent.futures.ThreadPoolExecutor = limited_executor


_global_lock = threading.Lock()
_next_global_request = 0.0

_host_locks_guard = threading.Lock()
_host_locks = {}

_robots_cache = {}


def global_pace():
    global _next_global_request

    with _global_lock:
        now = time.monotonic()
        slot = max(now, _next_global_request)
        _next_global_request = slot + GLOBAL_REQUEST_INTERVAL
        delay = slot - now

    if delay > 0:
        time.sleep(delay)


def get_host_lock(origin):
    with _host_locks_guard:
        lock = _host_locks.get(origin)

        if lock is None:
            lock = threading.Lock()
            _host_locks[origin] = lock

        return lock


def make_robots_policy(allowed, parser=None):
    delay = DEFAULT_HOST_INTERVAL

    if parser is not None:
        try:
            crawl_delay = parser.crawl_delay(BOT_UA)

            if crawl_delay is None:
                crawl_delay = parser.crawl_delay("*")

            if crawl_delay is not None:
                delay = max(delay, float(crawl_delay))
        except Exception:
            pass

        try:
            request_rate = parser.request_rate(BOT_UA)

            if request_rate is None:
                request_rate = parser.request_rate("*")

            if request_rate and request_rate.requests > 0:
                delay = max(
                    delay,
                    float(request_rate.seconds)
                    / float(request_rate.requests),
                )
        except Exception:
            pass

    return {
        "allowed": allowed,
        "parser": parser,
        "delay": delay,
        "next_request": 0.0,
    }


def load_robots(origin):
    cached = _robots_cache.get(origin)

    if cached is not None:
        return cached

    robots_url = origin + "/robots.txt"

    request = urllib.request.Request(
        robots_url,
        headers={"User-Agent": BOT_UA},
    )

    global_pace()

    try:
        with _original_urlopen(
            request,
            timeout=ROBOTS_TIMEOUT,
        ) as response:

            if response.getcode() != 200:
                policy = make_robots_policy(False)
            else:
                content = response.read(512 * 1024)
                text = content.decode("utf-8", "replace")

                parser = urllib.robotparser.RobotFileParser()
                parser.set_url(robots_url)
                parser.parse(text.splitlines())

                policy = make_robots_policy(True, parser)

    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            parser = urllib.robotparser.RobotFileParser()
            parser.set_url(robots_url)
            parser.parse([])

            policy = make_robots_policy(True, parser)
        else:
            policy = make_robots_policy(False)

    except Exception:
        policy = make_robots_policy(False)

    _robots_cache[origin] = policy
    return policy


def get_origin(url):
    parsed = urllib.parse.urlsplit(url)

    if parsed.scheme.lower() not in ("http", "https"):
        return None

    if not parsed.hostname:
        return None

    return (
        parsed.scheme.lower()
        + "://"
        + parsed.netloc.lower()
    )


def paced_urlopen(*args, **kwargs):
    if not args:
        raise ValueError("A URL or Request is required.")

    request = args[0]

    if isinstance(request, urllib.request.Request):
        url = request.full_url
        request.add_header("User-agent", BOT_UA)
    else:
        url = str(request)

    origin = get_origin(url)

    if origin is None:
        return _original_urlopen(*args, **kwargs)

    host_lock = get_host_lock(origin)

    with host_lock:
        policy = load_robots(origin)

        if not policy["allowed"]:
            raise urllib.error.URLError(
                "Crawling blocked: robots.txt could not be "
                "verified for " + origin
            )

        parser = policy["parser"]

        if parser is not None:
            try:
                permitted = parser.can_fetch(BOT_UA, url)
            except Exception:
                permitted = False

            if not permitted:
                raise urllib.error.URLError(
                    "Request disallowed by robots.txt: " + url
                )

        now = time.monotonic()
        host_slot = max(now, policy["next_request"])
        host_delay = host_slot - now

        if host_delay > 0:
            time.sleep(host_delay)

        policy["next_request"] = (
            max(time.monotonic(), host_slot)
            + policy["delay"]
        )

        global_pace()

        return _original_urlopen(*args, **kwargs)


urllib.request.urlopen = paced_urlopen


def main():
    crawler_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "run.py",
    )

    if not os.path.isfile(crawler_path):
        raise FileNotFoundError(
            "Cannot find the existing crawler: " + crawler_path
        )

    output_path = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "out/posts.json"
    )

    sys.argv = [crawler_path, output_path]

    # Load the existing crawler without starting it immediately.
    namespace = runpy.run_path(
        crawler_path,
        run_name="donut4u_crawler_runtime",
    )

    crawl = namespace["crawl"]

    # Apply limits after the existing crawler configuration loads.
    crawl.CANDIDATES_PER_TOPIC = MAX_CANDIDATES_PER_TOPIC
    namespace["EXTRA_MAX_PER_TOPIC"] = MAX_EXTRA_PER_TOPIC

    # Preserve the existing report.txt output.
    report_path = os.path.join(
        os.path.dirname(output_path) or ".",
        "report.txt",
    )

    sys.stdout = namespace["Tee"](report_path)

    # Run the existing 12-topic crawler.
    crawl.main(output_path)


if __name__ == "__main__":
    main()
