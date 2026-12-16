#!/usr/bin/env python3
"""Donut4U rate-limited crawler launcher with redirect-aware robots checks."""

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
MAX_CANDIDATES_PER_TOPIC = 40
MAX_EXTRA_PER_TOPIC = 15
# The slow, polite pace needs more time to reach all 12 topics.
# Keep BUDGET below the 20 minute limit in crawl.yml.
SEARCH_SECONDS = 14 * 60
TOTAL_BUDGET_SECONDS = 17 * 60

# More Philippine news feeds for each topic (all public RSS feeds).
# The report.txt of each run shows which ones work. Remove dead ones.
MORE_FEEDS = {
    "balita": [
        ("Inquirer Full", "https://www.inquirer.net/fullfeed/"),
        ("Inquirer Latest", "https://newsinfo.inquirer.net/category/latest-stories/feed"),
        ("Inquirer Nation", "https://newsinfo.inquirer.net/category/inquirer-headlines/nation/feed"),
        ("Inquirer Metro", "https://newsinfo.inquirer.net/category/inquirer-headlines/metro/feed"),
        ("Inquirer Global Nation", "https://globalnation.inquirer.net/feed"),
        ("Philstar World", "https://www.philstar.com/rss/world"),
        ("Pilipino Star Bansa", "https://www.philstar.com/rss/pilipino-star-ngayon/bansa"),
        ("Pilipino Star Metro", "https://www.philstar.com/rss/pilipino-star-ngayon/metro"),
        ("Pang-Masa", "https://www.philstar.com/rss/pang-masa"),
        ("Banat", "https://www.philstar.com/rss/banat"),
        ("Interaksyon", "https://interaksyon.philstar.com/feed/"),
        ("Philnews", "https://philnews.ph/feed/"),
        ("Eagle News", "https://www.eaglenews.ph/feed/"),
        ("Current PH", "https://currentph.com/feed/"),
        ("Our Daily News", "https://ourdailynewsonline.com/feed/"),
    ],
    "lokal": [
        ("Inquirer Regions", "https://newsinfo.inquirer.net/category/latest-stories/regions-latest-stories/feed"),
        ("Cebu Daily News", "https://cebudailynews.inquirer.net/feed"),
        ("Pilipino Star Probinsiya", "https://www.philstar.com/rss/pilipino-star-ngayon/probinsiya"),
        ("The Freeman", "https://www.philstar.com/rss/the-freeman"),
        ("SunStar", "https://www.sunstar.com.ph/api/v1/collections/home.rss"),
        ("Davao Today", "https://davaotoday.com/feed/"),
        ("Panay News", "https://www.panaynews.net/feed/"),
        ("Visayan Daily Star", "https://visayandailystar.com/feed/"),
        ("Punto Central Luzon", "https://punto.com.ph/feed/"),
        ("Metro Cebu News", "https://metrocebu.news/feed/"),
        ("Summit Express", "https://feeds.feedburner.com/TheSummitExpress"),
        ("Sunday Punch", "https://punch.dagupan.com/feed/"),
    ],
    "bago": [
        ("Inquirer Business", "https://business.inquirer.net/feed"),
        ("Philstar Business", "https://www.philstar.com/rss/business"),
        ("Inquirer Economy", "https://business.inquirer.net/category/latest-stories/economy/feed"),
    ],
    "viral": [
        ("Get Real Philippines", "https://www.getrealphilippines.com/feed/"),
        ("Wazzup PH", "https://www.wazzup.ph/feed/"),
        ("Pinoystop", "https://www.pinoystop.com/feed/"),
        ("Interaksyon Trends", "https://interaksyon.philstar.com/trends-spotlights/feed/"),
        ("Interaksyon Rumor Cop", "https://interaksyon.philstar.com/rumor-cop/feed/"),
    ],
    "haha": [
        ("Inquirer Comics", "https://entertainment.inquirer.net/category/comics/feed"),
    ],
    "uso": [
        ("Interaksyon Hobbies", "https://interaksyon.philstar.com/hobbies-interests/feed/"),
        ("Manila Shopper", "https://www.manilashopper.com/feeds/posts/default?alt=rss"),
        ("Inquirer Tourism", "https://business.inquirer.net/category/latest-stories/tourism-and-transportation/feed"),
    ],
    "libangan": [
        ("Pilipino Star Showbiz", "https://www.philstar.com/rss/pilipino-star-ngayon/showbiz"),
        ("Rappler Entertainment", "https://www.rappler.com/entertainment/feed/"),
        ("Manila Times Entertainment", "https://www.manilatimes.net/entertainment-lifestyle/feed"),
        ("Inquirer Movies", "https://entertainment.inquirer.net/category/latest-stories/movies/feed"),
        ("Inquirer Indie Films", "https://entertainment.inquirer.net/category/latest-stories/indie-films/feed"),
        ("Brigada Showbiz", "https://www.brigadanews.ph/category/showbiz/feed/"),
        ("Eagle News Entertainment", "https://www.eaglenews.ph/category/entertainment/feed/"),
        ("Manila Concert Scene", "https://mnlconcertscene.com/feed/"),
        ("ABS-CBN", "https://www.abs-cbn.com/feed"),
    ],
    "chika": [
        ("Starmometer", "https://starmometer.com/feed/"),
        ("Wazzup Entertainment", "https://www.wazzup.ph/category/entertainment/feed/"),
        ("Buzzsetter", "https://buzzsetter.com/category/entertainment/feed/"),
        ("Interaksyon Celebrities", "https://interaksyon.philstar.com/celebrities/feed/"),
        ("Rod Magaru", "https://rodmagaru.com/feed/"),
        ("Flow Galindez", "https://www.flowgalindez.com/category/entertainment/feed/"),
        ("Ryan San Juan", "https://www.ryansanjuan.com/category/entertainment/feed/"),
        ("LionhearTV", "https://www.lionheartv.net/feed/"),
    ],
    "sports": [
        ("Rappler Sports", "https://www.rappler.com/sports/feed/"),
        ("Manila Times Sports", "https://www.manilatimes.net/sports/feed"),
        ("Inquirer PBA", "https://pba.inquirer.net/feed"),
        ("Inquirer Basketball", "https://sports.inquirer.net/category/latest-stories/basketball/feed"),
        ("Inquirer Volleyball", "https://sports.inquirer.net/category/latest-stories/volleyball/feed"),
        ("Inquirer Football", "https://sports.inquirer.net/category/latest-stories/football/feed"),
        ("Inquirer Boxing MMA", "https://sports.inquirer.net/category/latest-stories/boxing-mma/feed"),
        ("Inquirer Other Sports", "https://sports.inquirer.net/category/other-sports/feed"),
        ("Pilipino Star Palaro", "https://www.philstar.com/rss/pilipino-star-ngayon/palaro"),
        ("Tiebreaker Times", "https://tiebreakertimes.com.ph/feed"),
        ("Sports Bytes", "https://sportsbytes.com.ph/feed/"),
        ("SportsHub PH", "https://sportshubph.com/feed/"),
        ("PhilNews Sports", "https://philnews.ph/category/sports/feed/"),
        ("PTV Sports", "https://ptvnews.ph/category/sports/feed/"),
        ("Edge Davao Sports", "https://edgedavao.net/category/sports/feed/"),
        ("MindaNews Sports", "https://mindanews.com/category/sports/feed/"),
        ("Panay News Sports", "https://www.panaynews.net/category/sports/feed/"),
        ("Visayan Daily Star Sports", "https://visayandailystar.com/category/sports/feed/"),
        ("Batas Sportiva", "https://batassportiva.com/feed/"),
        ("Pinoy Football", "https://pinoyfootball.com/feed/"),
        ("Dugout PH", "https://feeds.feedburner.com/DugoutPH"),
        ("Sunday Punch Sports", "https://punch.dagupan.com/category/sports/feed/"),
    ],
    "tekno": [
        ("Rappler Technology", "https://rappler.com/technology/feed"),
        ("BusinessWorld Technology", "https://bworldonline.com/technology/feed"),
        ("Inquirer Esports", "https://esports.inquirer.net/feed"),
        ("Inquirer Tech Headlines", "https://technology.inquirer.net/category/headlines/feed"),
        ("Inquirer How To", "https://technology.inquirer.net/category/how-to/feed"),
        ("Unbox PH", "https://unbox.ph/feed"),
        ("NoypiGeeks", "https://noypigeeks.com/feed"),
        ("TechnoBaboy", "https://technobaboy.com/feed"),
        ("TechPinas", "https://feeds.feedburner.com/Techpinas"),
        ("Gizguide", "https://www.gizguide.com/feeds/posts/default?alt=rss"),
        ("GadgetMatch", "https://gadgetmatch.com/feed"),
        ("Gadgets Magazine", "https://gadgetsmagazine.com.ph/feed"),
        ("Gadget Pilipinas", "https://gadgetpilipinas.net/feed"),
        ("Back End News", "https://backendnews.net/feed"),
        ("Newsbytes PH", "https://newsbytes.ph/feed"),
        ("REVU Philippines", "https://revu.com.ph/feed"),
        ("Technophile PH", "https://technophileph.com/feed"),
        ("Tech Patrol", "https://techpatrl.com/feed"),
        ("TechBeatPH", "https://techbeatph.com/feed"),
        ("Jam Online Gaming", "https://jamonline.ph/feed"),
        ("Davao Geek Hub", "https://davaogeekhub.com/feed"),
        ("Pinoy Techno Guide", "https://pinoytechnoguide.com/feed"),
    ],
}


def add_more_feeds(crawl):
    for tid, extra in MORE_FEEDS.items():
        cfg = crawl.TOPICS.get(tid)
        if cfg is None:
            continue
        have = {url for _, url in cfg["feeds"]}
        cfg["feeds"] = list(cfg["feeds"]) + [
            (name, url) for name, url in extra if url not in have
        ]


_original_executor = concurrent.futures.ThreadPoolExecutor
_original_urlopen = urllib.request.urlopen

_global_lock = threading.Lock()
_next_global_request = 0.0

_host_guard = threading.Lock()
_host_locks = {}
_robots_cache = {}
_robots_guard = threading.Lock()


def limited_executor(
    max_workers=None,
    thread_name_prefix="",
    initializer=None,
    initargs=(),
):
    requested = max_workers or MAX_WORKERS
    return _original_executor(
        max_workers=max(1, min(requested, MAX_WORKERS)),
        thread_name_prefix=thread_name_prefix,
        initializer=initializer,
        initargs=initargs,
    )


concurrent.futures.ThreadPoolExecutor = limited_executor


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
    with _host_guard:
        if origin not in _host_locks:
            _host_locks[origin] = threading.Lock()
        return _host_locks[origin]


def get_origin(url):
    parsed = urllib.parse.urlsplit(url)

    if parsed.scheme.lower() not in ("http", "https"):
        return None

    if not parsed.hostname:
        return None

    try:
        port = parsed.port
    except ValueError:
        return None

    host = parsed.hostname.lower()

    if ":" in host and not host.startswith("["):
        host = "[" + host + "]"

    default_port = (
        parsed.scheme.lower() == "http" and port == 80
    ) or (
        parsed.scheme.lower() == "https" and port == 443
    )

    authority = host if port is None or default_port else f"{host}:{port}"

    return f"{parsed.scheme.lower()}://{authority}"


def make_robots_policy(allowed, parser=None):
    delay = DEFAULT_HOST_INTERVAL

    if parser is not None:
        try:
            value = parser.crawl_delay(BOT_UA)
            if value is None:
                value = parser.crawl_delay("*")
            if value is not None:
                delay = max(delay, float(value))
        except Exception:
            pass

        try:
            rate = parser.request_rate(BOT_UA)
            if rate is None:
                rate = parser.request_rate("*")
            if rate and rate.requests > 0:
                delay = max(
                    delay,
                    float(rate.seconds) / float(rate.requests),
                )
        except Exception:
            pass

    return {
        "allowed": allowed,
        "parser": parser,
        "delay": delay,
        "next_request": 0.0,
    }


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Do not follow redirects while retrieving robots.txt."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_robots_opener = urllib.request.build_opener(
    NoRedirectHandler()
)


def load_robots(origin):
    with _robots_guard:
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
            with _robots_opener.open(
                request,
                timeout=ROBOTS_TIMEOUT,
            ) as response:
                if response.getcode() != 200:
                    policy = make_robots_policy(False)
                else:
                    content = response.read(512 * 1024)
                    parser = urllib.robotparser.RobotFileParser()
                    parser.set_url(robots_url)
                    parser.parse(
                        content.decode(
                            "utf-8", "replace"
                        ).splitlines()
                    )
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


def authorize_url(url):
    origin = get_origin(url)

    if origin is None:
        raise urllib.error.URLError(
            "Only HTTP and HTTPS requests are allowed."
        )

    lock = get_host_lock(origin)

    with lock:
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
        slot = max(now, policy["next_request"])
        policy["next_request"] = slot + policy["delay"]

    delay = slot - now
    if delay > 0:
        time.sleep(delay)

    global_pace()


class RobotsRedirectHandler(
    urllib.request.HTTPRedirectHandler
):
    """Authorize and pace each redirect destination."""

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        absolute_url = urllib.parse.urljoin(
            req.full_url, newurl
        )

        authorize_url(absolute_url)

        return super().redirect_request(
            req, fp, code, msg, headers, absolute_url
        )


# Install the redirect-aware opener used by urllib.request.urlopen.
_redirect_opener = urllib.request.build_opener(
    RobotsRedirectHandler()
)
urllib.request.install_opener(_redirect_opener)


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
        raise urllib.error.URLError(
            "Only HTTP and HTTPS requests are allowed."
        )

    authorize_url(url)

    # Redirects are checked by RobotsRedirectHandler.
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

    namespace = runpy.run_path(
        crawler_path,
        run_name="donut4u_crawler_runtime",
    )

    crawl = namespace["crawl"]

    add_more_feeds(crawl)
    crawl.CANDIDATES_PER_TOPIC = MAX_CANDIDATES_PER_TOPIC
    crawl.COLLECT_SECONDS = SEARCH_SECONDS
    crawl.BUDGET_SECONDS = TOTAL_BUDGET_SECONDS
    namespace["EXTRA_MAX_PER_TOPIC"] = MAX_EXTRA_PER_TOPIC

    report_path = os.path.join(
        os.path.dirname(output_path) or ".",
        "report.txt",
    )

    sys.stdout = namespace["Tee"](report_path)

    crawl.main(output_path)


if __name__ == "__main__":
    main()
