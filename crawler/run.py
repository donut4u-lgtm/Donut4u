#!/usr/bin/env python3
"""
donut4u crawler, part 2. It starts crawl.py and adds MORE of the internet:
Reddit, Tumblr, WordPress blogs, Medium, Mastodon and more.
It also writes a report (out/report.txt) so we can see what worked.

Run:  python3 crawler/run.py out/posts.json
"""
import datetime as dt
import html
import json
import os
import unicodedata
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl  # noqa: E402

EXTRA_MAX_PER_TOPIC = 80

TAGS = {
    'viral': ['pinoyviral', 'viralph', 'philippines', 'viral'],
    'haha': ['pinoyhumor', 'funnystory', 'filipinohumor', 'pinoymemes', 'humor', 'funny', 'jokes', 'comedy', 'kwento'],
    'bago': ['philippines', 'pilipinas', 'manila'],
    'uso': ['pinoytrend', 'trending', 'tiktok', 'fashion', 'viralph'],
    'balita': ['philippines', 'pilipinas', 'manila'],
    'chika': ['pinoyshowbiz', 'celebrity', 'showbiz', 'kpop', 'actor'],
    'pagkain': ['filipinofood', 'pinoyfood', 'adobo', 'recipe', 'foodie', 'streetfood'],
    'libangan': ['opm', 'pinoymovie', 'movies', 'music', 'netflix', 'anime'],
    'sports': ['gilas', 'pba', 'basketball', 'volleyball', 'boxing', 'nba'],
    'tekno': ['philippinestech', 'gcash', 'gadgets', 'smartphone', 'ai', 'android'],
    'pagibig': ['pinoylove', 'hugot', 'filipinolove', 'relationship', 'lovestory'],
    'lokal': ['cebu', 'davao', 'iloilo', 'baguio', 'mindanao', 'philippines'],
}

# Tags used for EVERY column. The crawler then puts each post in the right column.
SHARED_TAGS = ['pinoy', 'pinay', 'filipino', 'tagalog', 'pilipinas', 'pinoyblog', 'kwentongpinoy']

# More real web searches (any website) written like a Filipino would search
EXTRA_WEB = {
    'haha': ['pinoy jokes', 'kwentong pinoy nakakatawa', 'funny pinoy blog', 'tawa pinoy kwento',
             'nakakatawang pangyayari', 'pinoy humor blog', 'jokes tagalog', 'nakakatawang kwento ng buhay'],
    'viral': ['bagong uso Pinoy viral', 'sumikat na sayaw TikTok Pinoy', 'viral challenge Pilipinas', 'viral sa Pilipinas', 'pinag-usapan sa social media Pilipinas', 'viral video Pinoy', 'kumakalat sa social media Pilipinas', 'netizens react viral Pinoy', 'trending sa Pinoy ngayon', 'bagong uso ngayon sa mga Pinoy', 'patok na patok sa mga Pinoy', 'new craze Philippines', 'latest viral gadget Philippines', 'bagong labas na pinag-uusapan', 'pumatok sa Pinoy', 'everyone is talking about Philippines'],
    'uso': ['uso ngayon sa mga Pinoy', 'bagong trend Pilipinas'],
    'chika': ['chika showbiz Pinoy blog', 'artista balita blog Pilipinas'],
    'pagkain': ['pinoy recipe blog', 'kainan sa Maynila blog', 'food blog Philippines'],
    'libangan': ['pinoy movie review blog', 'OPM bagong kanta blog'],
    'sports': ['PBA UAAP blog balita', 'Pinoy atleta'],
    'tekno': ['tech blog Philippines', 'gadget review Pilipinas blog'],
    'pagibig': ['hugot pinoy blog', 'kwento ng pag-ibig blog Pilipinas'],
    'lokal': ['balita probinsya blog', 'Cebu Davao Iloilo blog balita'],
    'bago': ['bagong labas sa Pilipinas', 'inilunsad na bagong produkto Pilipinas', 'bagong bukas na lugar sa Maynila', 'new release Philippines', 'just launched Philippines', 'bagong tuklas Pilipinas', 'bagong atraksyon Pilipinas', 'bagong programa para sa mga Pinoy'],
    'balita': ['komunidad Pilipinas balita blog'],
}

PH_WORDS = re.compile(r"pinoy|pinay|filipin|philippin|pilipin|\.ph\b|manila|cebu|davao|tagalog|luzon|mindanao|visayas|"
                      r"\bkwento\b|\bhugot\b|\bpoy\b|\bpaano\b|\bpara sa\b", re.I)
TAGALOG_STOP = re.compile(r"\b(ang|mga|ng|kasi|naman|talaga|yung|ako|ikaw|siya|natin|namin|hindi|lang|din|rin|pero|po|ba|na)\b", re.I)


def is_pinoy(item):
    text = ' '.join([item.get('title', ''), item.get('desc', ''), item.get('url', ''), item.get('source', '')])
    if PH_WORDS.search(text):
        return True
    return len(TAGALOG_STOP.findall(text)) >= 3


EN_WORDS = set("the and of to in is for on with at from by this that you it as are be new how why what who when after before about into over more your they their have has was were will not but can".split())
TL_WORDS = set("ang mga ng sa kasi naman talaga yung ako hindi lang pero po para ay si ni kay na ito nasa ko mo natin sila namin kayo siya niya nila pa din rin ba pag kung daw raw bakit paano saan sino ano may mayroon wala".split())
OTHER_WORDS = set("na je se jsou pro za ale jako nebo che sono questo nel dalam atau pada ini itu dari dengan que los las una uma nao não para por con der die das und nicht fur für est les des une pour dans che della dan yang dengan untuk adalah een het niet van pra voce você esta está tambem também muito el la del mas pero como isso esse essa com mais sobre ein mit auf ist sind sich wie aber oder noch auch".split())
OTHER_WORDS -= {'para', 'pero', 'na', 'la', 'se'}


REGIONAL = re.compile(r"\b(ilocano|ilokano|bisaya|cebuano|hiligaynon|ilonggo|waray|kapampangan|bikol|bicolano|"
                      r"dagiti|iti|nakem|kadi|kaayo|unsa|dili|gyud|naa|mao|ayna|kitaen|nagpadayon)\b", re.I)


PROPAGANDA_SITES = re.compile(r"cgtn|cri\.cn|\.cri\.|xinhua|chinadaily|globaltimes|peopledaily|rt\.com|sputnik|tass\.|"
                              r"presstv|telesur|kcna|pinoy-publiko|politiko|trollhunt|pilipinasdaily", re.I)

PAGE_JUNK = re.compile(
    r"official website|wikipedia|^home\b|\bhome page\b|latest news -|trending on|top \d+ (movies|videos)|"
    r"exchange rate|usd to php|peso rate|convert|palitan|presyo ng ginto|gold price|archives?\b|chords|schedule \||"
    r"sign in|log in|login|directions|how to get to|goodnovel|tripadvisor|yelp|zomato|currency|forex|"
    r"best .* software|local seo|tool supplier|flight planning|apartment in the philippines|"
    r"^how to (choose|get|start|apply)|ultimate guide|buyer'?s guide|trends and challenges|youtube trending|"
    r"philippine news agency|news, politics|official site|privacy policy|terms of|careers|contact us", re.I)

POLITICAL_NAMES = re.compile(r"cayetano|remulla|romualdez|escudero|zubiri|lacson|hontiveros|pimentel|villar|sotto iii|"
                             r"house speaker|\bdy\b|bato\b|dela rosa|ridon|tinio|castro|leila de lima|robredo|"
                             r"ayuda|aid proposal|\bncr\b|\bnbi\b|\bpnp\b|\bafp\b", re.I)


def generic_page(c):
    """A search result that is a menu / homepage / directory, not a real post."""
    title = c.get('title', '')
    if PAGE_JUNK.search(title):
        return True
    if c.get('video_id') or not (c.get('web') or c.get('search')):
        return False
    if title.lower().rstrip('. ').endswith('facebook') and len(title) < 50:
        return True      # a page name, not a post
    if len(title) < 25:
        return True
    try:
        path = urllib.parse.urlparse(c.get('url', '')).path.strip('/')
    except Exception:
        path = ''
    if len(path) < 8 and 'facebook.com' not in c.get('url', '') and 'tiktok.com' not in c.get('url', ''):
        return True       # a homepage or a section page
    if path.split('/')[-1] in ('videos', 'showbiz', 'entertainment', 'news', 'sports', 'lifestyle', 'latest', 'trending'):
        return True
    return False


def lang_ok(item):
    """Keep only Tagalog and English. Everything else is dropped."""
    text = unicodedata.normalize('NFKC', ' '.join([item.get('title', ''), item.get('desc', ''), item.get('source', '')]))
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    # any other alphabet (Korean, Chinese, Japanese, Thai, Arabic, Russian, ...)
    if sum(1 for ch in letters if ord(ch) > 0x24F) >= 2:
        return False
    # accented letters (Czech, Spanish, Portuguese, German, French, Vietnamese, ...)
    accents = sum(1 for ch in letters if 0xC0 <= ord(ch) <= 0x24F)
    if accents >= 3 or accents / len(letters) > 0.03:
        return False
    if len(REGIONAL.findall(text)) >= 1:
        return False
    words = re.findall(r"[a-zA-Z']+", text.lower())
    en = sum(1 for w in words if w in EN_WORDS)
    tl = sum(1 for w in words if w in TL_WORDS)
    other = sum(1 for w in words if w in OTHER_WORDS)
    if other >= 2 and other > en + tl:
        return False
    if en + tl == 0 and len(words) >= 9:
        return False
    return True


FETCH_CACHE = {}

HAHA_TAGS = {'pinoyhumor', 'funnystory', 'filipinohumor', 'pinoymemes', 'humor', 'funny', 'jokes', 'comedy', 'kwento'}
HAHA_VIDEO_QUERIES = ['funny pinoy', 'nakakatawa pinoy', 'pinoy comedy skit', 'pinoy prank', 'funny filipino stories',
                      'pinoy jokes', 'pinoy try not to laugh', 'tawa pinoy', 'pinoy funny moments', 'kwentong barbero']
SENTINEL = 'https://no-picture.invalid/none'


REDDIT_EXTRA = {
    'haha': ['funny pinoy story', 'nakakatawa pinoy', 'funny filipino experience', 'tawa'],
    'pagibig': ['hugot', 'love story pinoy'],
}


# ----------------------------------------------------------------- fetching
def fetch2(url, timeout=8, maxbytes=400_000, accept='text/html,application/xhtml+xml,*/*'):
    req = urllib.request.Request(url, headers={
        'User-Agent': crawl.UA,
        'Accept': accept,
        'Accept-Language': 'en-PH,en;q=0.9,fil;q=0.8',
        'Cookie': 'CONSENT=YES+1; SOCS=CAI',
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(maxbytes)
            m = re.search(r'charset=([\w-]+)', r.headers.get('Content-Type', ''))
            enc = m.group(1) if m else 'utf-8'
            return r.status, data.decode(enc, 'replace'), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, '', url
    except Exception:
        return 0, '', url


crawl.fetch = fetch2


# ------------------------------------------------------------------ parsers
def first_img(text):
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', text or '', re.I)
    return html.unescape(m.group(1)) if m else ''


def feed_items(xml, source):
    """Reads RSS and Atom feeds."""
    out = []
    blocks = re.findall(r'<item[ >].*?</item>', xml, re.S) or re.findall(r'<entry[ >].*?</entry>', xml, re.S)
    for raw in blocks:
        title = crawl.strip_tags(crawl.tag(raw, 'title'))
        link = crawl.tag(raw, 'link')
        if not link:
            m = re.search(r'<link[^>]+href=["\']([^"\']+)["\']', raw)
            link = html.unescape(m.group(1)) if m else ''
        body_html = html.unescape(crawl.tag(raw, 'description') or crawl.tag(raw, 'content')
                                  or crawl.tag(raw, 'summary') or crawl.tag(raw, 'content:encoded'))
        img = ''
        m = re.search(r'<(?:media:thumbnail|media:content|enclosure)[^>]*url=["\']([^"\']+)["\']', raw)
        if m:
            img = html.unescape(m.group(1))
        if not img:
            img = first_img(body_html)
        date = (crawl.tag(raw, 'pubDate') or crawl.tag(raw, 'published')
                or crawl.tag(raw, 'updated') or crawl.tag(raw, 'dc:date'))
        if not title or not link.startswith('http'):
            continue
        item = crawl.web_candidate(title, link, body_html, source)
        item['image'] = img if img.startswith('http') else ''
        if date:
            item['published'] = crawl.parse_date(date)
        out.append(item)
    return out


def wordpress_items(text):
    data = json.loads(text)
    out = []
    for p in data.get('posts', []):
        title = crawl.strip_tags(p.get('title', ''))
        url = p.get('URL', '')
        if not title or not url.startswith('http'):
            continue
        item = crawl.web_candidate(title, url, p.get('excerpt', ''), p.get('site_name') or 'wordpress')
        img = p.get('featured_image') or (p.get('post_thumbnail') or {}).get('URL') or ''
        item['image'] = img if img.startswith('http') else ''
        if p.get('date'):
            item['published'] = crawl.parse_date(p['date'])
        out.append(item)
    return out


def mastodon_items(text):
    data = json.loads(text)
    out = []
    for s in data:
        url = s.get('url', '')
        body = crawl.strip_tags(s.get('content', ''))
        card = s.get('card') or {}
        title = crawl.strip_tags(card.get('title', '')) or crawl.shorten(body, 120)
        if not title or not url.startswith('http'):
            continue
        img = ''
        for a in s.get('media_attachments', []):
            if a.get('type') in ('image', 'video', 'gifv') and a.get('preview_url'):
                img = a['preview_url']
                break
        if not img:
            img = card.get('image') or ''
        src = (s.get('account') or {}).get('display_name') or 'mastodon'
        item = crawl.web_candidate(title, card.get('url') or url, body, src)
        item['image'] = img
        if s.get('created_at'):
            item['published'] = crawl.parse_date(s['created_at'])
        out.append(item)
    return out


# ------------------------------------------------- videos (open video sites)
PIPED = ['https://pipedapi.kavin.rocks', 'https://pipedapi.adminforge.de',
         'https://api.piped.private.coffee']
INVIDIOUS = ['https://yewtu.be', 'https://inv.nadeko.net', 'https://invidious.nerdvpn.de']


def video_candidate(vid, title, author, when):
    c = crawl.web_candidate(title, f'https://www.youtube.com/watch?v={vid}', '', author or 'YouTube')
    c['video_id'] = vid
    c['image'] = f'https://i.ytimg.com/vi/{vid}/hqdefault.jpg'
    c['published'] = when
    c['web'] = False
    return c


def video_search(query, days=7):
    q = urllib.parse.quote_plus(query)
    now = crawl.NOW
    for base in PIPED:
        code, text, _ = crawl.fetch(f'{base}/search?q={q}&filter=videos', timeout=10,
                                    maxbytes=900_000, accept='application/json,*/*')
        if code == 200 and text:
            try:
                out = []
                for it in json.loads(text).get('items', []):
                    m = re.search(r'v=([0-9A-Za-z_-]{11})', it.get('url', ''))
                    ms = it.get('uploaded') or 0
                    if not m or not ms:
                        continue
                    when = dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)
                    if (now - when) > dt.timedelta(days=days):
                        continue
                    out.append(video_candidate(m.group(1), crawl.strip_tags(it.get('title', '')),
                                               it.get('uploaderName'), min(when, now)))
                return out, f'{base} HTTP 200, {len(out)} videos'
            except Exception:
                pass
    for base in INVIDIOUS:
        code, text, _ = crawl.fetch(f'{base}/api/v1/search?q={q}&type=video&sort_by=upload_date',
                                    timeout=10, maxbytes=900_000, accept='application/json,*/*')
        if code == 200 and text:
            try:
                out = []
                for it in json.loads(text):
                    vid = it.get('videoId')
                    sec = it.get('published') or 0
                    if not vid or not sec:
                        continue
                    when = dt.datetime.fromtimestamp(sec, dt.timezone.utc)
                    if (now - when) > dt.timedelta(days=days):
                        continue
                    out.append(video_candidate(vid, crawl.strip_tags(it.get('title', '')),
                                               it.get('author'), min(when, now)))
                return out, f'{base} HTTP 200, {len(out)} videos'
            except Exception:
                pass
    return [], 'no open video site answered'


# ------------------------------------------- what Filipinos are watching now
VIRAL_RE = re.compile(r"viral|trending|netizens?|pinag-?usapan|kumalat|kumakalat|nag-?trending|usap-?usapan|pumutok|"
                      r"pinagkaguluhan|sumikat|umani ng|hinangaan|pinusuan|binatikos|million views|milyong|"
                      r"shookt?|nakakaantig|sikat ngayon|kinagigiliwan|pinag-uusapan|nagpa-?viral|nag-viral|"
                      r"craze|fad\b|hype|buzz|patok|pumatok|pumapatok|sumisikat|nauubos|sold out|kinahuhumalingan|"
                      r"bagong uso|uso ngayon|bagong labas|inilunsad|just launched|everyone is talking|"
                      r"people are talking|gustong-gusto|hit na hit|all the rage|goes viral|went viral|trend\b", re.I)


NEWSY = re.compile(r'senado|senate|duterte|\bicc\b|impeach|marcos|pbbm|sara\b|congress|kongreso|korte|court|pulis|police|arrest|arestado|patay|killed|bagyo|typhoon|lindol|earthquake|flood|baha|\bdoe\b|\bdoj\b|politic|election|halalan|\bsona\b|rally|protest|ekonomiya|economy|inflation|presyo|gobyerno|government|mayor|governor|senator|\bppp\b|dpwh|flood control|corruption|korapsyon', re.I)
POLITICS = re.compile(r"duterte|\bicc\b|marcos|pbbm|impeach|senado|senate|senator|kongreso|congress|\bvp\b|vice president|"
                      r"bise presidente|pangulo|president|ombudsman|comelec|halalan|election|plunder|korapsyon|corruption|"
                      r"flood control|dpwh|kakampink|\bdds\b|propaganda|troll|rally|protesta|protest|political|pulitik|"
                      r"dynast|mambabatas|lawmaker|solon|house of representatives|\bpalace\b|malaca[nñ]ang|"
                      r"drug war|war on drugs|sara duterte|bato dela rosa|trapo|oppositionist|oposisyon|administration|"
                      r"\bgov(?:ernment)?\b|gobyerno|\bdoj\b|\bdoh\b|\bdilg\b|supreme court|mayor|gobernador|governor", re.I)
LIVE_RE = re.compile(r'\blive\b|livestream|live stream|live update|is live|24/7|\U0001F534|premiere|replay|full episode|simulcast|watch live', re.I)


def trending_videos():
    """Videos that are trending in the Philippines right now."""
    now = crawl.NOW
    out, note = [], 'no open video site answered'
    for base in PIPED:
        code, text, _ = crawl.fetch(f'{base}/trending?region=PH', timeout=12, maxbytes=1_500_000,
                                    accept='application/json,*/*')
        if code == 200 and text:
            try:
                for it in json.loads(text)[:30]:
                    m = re.search(r'v=([0-9A-Za-z_-]{11})', it.get('url', ''))
                    if not m:
                        continue
                    ms = it.get('uploaded') or -1
                    when = now if ms <= 0 else min(dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc), now)
                    if (now - when) > dt.timedelta(days=14):
                        continue
                    out.append(video_candidate(m.group(1), crawl.strip_tags(it.get('title', '')),
                                               it.get('uploaderName'), when))
                return out, f'{base} trending: {len(out)} videos'
            except Exception:
                pass
    for kind in ('', '&type=Music'):
        for base in INVIDIOUS:
            code, text, _ = crawl.fetch(f'{base}/api/v1/trending?region=PH{kind}', timeout=12,
                                        maxbytes=1_500_000, accept='application/json,*/*')
            if code == 200 and text:
                try:
                    for it in json.loads(text)[:30]:
                        vid = it.get('videoId')
                        if not vid:
                            continue
                        sec = it.get('published') or 0
                        when = now if sec <= 0 else min(dt.datetime.fromtimestamp(sec, dt.timezone.utc), now)
                        if (now - when) > dt.timedelta(days=14):
                            continue
                        out.append(video_candidate(vid, crawl.strip_tags(it.get('title', '')), it.get('author'), when))
                    note = f'{base} trending{kind}: {len(out)} videos'
                    break
                except Exception:
                    pass
    return out, note


def google_trends():
    """What people in the Philippines are searching for right now."""
    code, xml, _ = crawl.fetch('https://trends.google.com/trending/rss?geo=PH', timeout=12,
                               accept='application/rss+xml,application/xml,text/xml,*/*')
    out = []
    if code == 200 and xml:
        for raw in re.findall(r'<item[ >].*?</item>', xml, re.S):
            term = crawl.strip_tags(crawl.tag(raw, 'title'))
            traffic = crawl.strip_tags(crawl.tag(raw, 'ht:approx_traffic'))
            pic = crawl.tag(raw, 'ht:picture')
            when = crawl.parse_date(crawl.tag(raw, 'pubDate'))
            for n in re.findall(r'<ht:news_item>.*?</ht:news_item>', raw, re.S)[:2]:
                title = crawl.strip_tags(crawl.tag(n, 'ht:news_item_title'))
                url = crawl.tag(n, 'ht:news_item_url')
                if not title or not url.startswith('http'):
                    continue
                src = crawl.strip_tags(crawl.tag(n, 'ht:news_item_source'))
                item = crawl.web_candidate(title, url, f'Trending sa Google: {term} ({traffic} searches)', src)
                item['image'] = crawl.tag(n, 'ht:news_item_picture') or pic
                item['published'] = when
                item['web'] = False
                out.append(item)
    return out, f'Google Trends PH: HTTP {code}, {len(out)} items'


def google_terms():
    code, xml, _ = crawl.fetch('https://trends.google.com/trending/rss?geo=PH', timeout=12,
                               accept='application/rss+xml,application/xml,text/xml,*/*')
    terms = []
    if code == 200 and xml:
        for raw in re.findall(r'<item[ >].*?</item>', xml, re.S):
            t = crawl.strip_tags(crawl.tag(raw, 'title'))
            if t and t not in terms:
                terms.append(t)
    return terms[:12]


def kworb_songs():
    """Songs that Filipinos play the most today (Spotify Philippines daily chart)."""
    code, page, _ = crawl.fetch('https://kworb.net/spotify/country/ph_daily.html', timeout=12, maxbytes=900_000)
    songs = []
    if code == 200 and page:
        for a, t in re.findall(r'<a href="[^"]*artist[^"]*">([^<]+)</a>\s*-\s*<a href="[^"]*track[^"]*">([^<]+)</a>', page):
            songs.append((html.unescape(a), html.unescape(t)))
    return songs[:12]


OPM_RE = re.compile(r"opm|pinoy|pilipin|filipin|tagalog|\bph\b|philippines|wish 107|myx|abs-cbn|star music|"
                    r"gma|viva|ivory|tarsier|o/c records|sony music philippines|universal records philippines|"
                    r"warner music philippines|offshoot|island records philippines|moira|ben&ben|sb19|bini|"
                    r"cup of joe|juan karlos|zack tabudlo|arthur nery|adie|janine|mrld|skusta clee|flow g|"
                    r"uncle dags|hev abi|raproject|jin dc|gloc|ben ?& ?ben|iv of spades|eraserheads|sugarfree|"
                    r"kz tandingan|nadine lustre|moonstar88|up dharma down|silent sanctuary|rivermaya|"
                    r"rey valera|regine|sarah geronimo|ogie alcasid|gary valenciano|lea salonga", re.I)


def viral_extra():
    """What Filipinos are searching for, watching and playing today."""
    now = crawl.NOW
    log, found = [], []
    songs = kworb_songs()
    log.append(f'EXTRA viral: {len(songs)} top songs')

    def song_job(item):
        artist, title = item
        try:
            vids, _ = video_search(f'{artist} {title}', 4000)
        except Exception:
            return []
        for v in vids:
            low = v['title'].lower()
            who = f"{v['title']} {v.get('source', '')} {artist} {title}"
            if title.lower().split('(')[0].strip() in low and (OPM_RE.search(who) or is_pinoy(
                    {'title': title, 'desc': '', 'url': '', 'source': v.get('source', '')})):
                v['pinoy_ok'] = True
                v['title'] = f'\U0001F3B5 {artist} - {title}'
                v['published'] = now
                return [v]
        return []

    with ThreadPoolExecutor(max_workers=6) as ex:
        songs_found = [x for out in ex.map(song_job, songs) for x in out]
    log.append(f'EXTRA viral: {len(songs_found)} song videos')
    return found + songs_found, log


# ------------------------------------------------------------------ sources
def jobs_for(tid, cfg):
    q = urllib.parse.quote_plus
    jobs = []
    tags = TAGS.get(tid, []) + SHARED_TAGS
    queries = list(cfg.get('wq', []))[:3] + REDDIT_EXTRA.get(tid, [])
    for text in queries:
        jobs.append(('Reddit search', 'feed',
                     f'https://www.reddit.com/search.rss?q={q(text)}&sort=new&t=week'))
    if tid in ('viral', 'bago', 'uso', 'balita', 'lokal', 'chika', 'sports', 'tekno'):
        jobs.append(('Reddit Philippines', 'feed', 'https://www.reddit.com/r/Philippines/new.rss'))
    if tid == 'haha':
        jobs.append(('Reddit funny', 'feed', 'https://www.reddit.com/r/Philippines/search.rss?q=funny&restrict_sr=1&sort=new&t=week'))
    for t in tags:
        jobs.append(('WordPress #' + t, 'wp',
                     f'https://public-api.wordpress.com/rest/v1.1/read/tags/{q(t)}/posts?number=20'))
        jobs.append(('Tumblr #' + t, 'feed', f'https://www.tumblr.com/tagged/{q(t)}/rss'))
        jobs.append(('Medium #' + t, 'feed', f'https://medium.com/feed/tag/{q(t)}'))
        jobs.append(('Mastodon #' + t, 'mast', f'https://mastodon.social/api/v1/timelines/tag/{q(t)}?limit=30'))
    return jobs


def run_job(job):
    name, kind, url = job
    if url in FETCH_CACHE:
        return FETCH_CACHE[url]
    result = run_job_real(job)
    FETCH_CACHE[url] = result
    return result


def run_job_real(job):
    name, kind, url = job
    accept = 'application/json,*/*' if kind in ('wp', 'mast') else 'application/rss+xml,application/atom+xml,text/xml,*/*'
    code, text, _ = crawl.fetch(url, timeout=10, maxbytes=700_000, accept=accept)
    items = []
    if code == 200 and text:
        try:
            if kind == 'wp':
                items = wordpress_items(text)
            elif kind == 'mast':
                items = mastodon_items(text)
            else:
                items = feed_items(text, name.split(' ')[0].lower())
        except Exception:
            items = []
    return name, code, items


def extra_for(tid, cfg):
    jobs = jobs_for(tid, cfg)
    log = []
    found = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for name, code, items in ex.map(run_job, jobs):
            log.append(f'EXTRA {name}: HTTP {code}, {len(items)} items')
            if tid == 'haha' and name.split('#')[-1] in HAHA_TAGS:
                for it in items:
                    it['trust'] = 'haha'
            found += items
    for text in EXTRA_WEB.get(tid, []):
        for fn in (crawl.bing_web, crawl.duck_web):
            key = fn.__name__ + text
            if key not in FETCH_CACHE:
                try:
                    FETCH_CACHE[key] = fn(text)
                except Exception:
                    FETCH_CACHE[key] = []
            got = FETCH_CACHE[key]
            log.append(f'EXTRA web {fn.__name__} "{text}": {len(got)} pages')
            found += [dict(g) for g in got]
    if tid == 'viral':
        try:
            got, vlog = viral_extra()
        except Exception as e:
            got, vlog = [], [f'EXTRA viral failed: {e}']
        log += vlog
        got = [g for g in got if not LIVE_RE.search(g['title'])]
        for g in got:
            g['trust'] = 'viral'
        found += got
        for fn in (trending_videos,):
            try:
                got, msg = fn()
            except Exception as e:
                got, msg = [], f'{fn.__name__} failed: {e}'
            log.append('EXTRA ' + msg)
            if fn is google_trends:
                got = [g for g in got if is_pinoy(g)]
            got = [g for g in got if not LIVE_RE.search(g['title'])]
            for g in got:
                g['trust'] = 'viral'
            found += got
    video_queries = list(cfg.get('ytq', []))[:4]
    days = 7
    if tid == 'haha':
        video_queries = HAHA_VIDEO_QUERIES
        days = 60
    for text in video_queries:
        vids, msg = video_search(text, days)
        if tid in ('haha', 'viral'):
            for v in vids:
                v['trust'] = tid
        log.append(f'EXTRA videos "{text}": {msg}')
        found += vids
    return found, log


original_collect = crawl.collect


def collect_more(tid, cfg):
    cands, yt, log = original_collect(tid, cfg)
    try:
        extra, elog = extra_for(tid, cfg)
    except Exception as e:
        extra, elog = [], [f'EXTRA failed: {e}']
    log += elog
    for item in cands + extra:
        m = crawl.YT_ID.search(item.get('url', ''))
        if m and not item.get('video_id'):
            item['video_id'] = m.group(1)
            item['image'] = f'https://i.ytimg.com/vi/{m.group(1)}/hqdefault.jpg'
    yt = [y for y in yt if lang_ok({'title': y.get('title', ''), 'desc': y.get('body', '')})]
    yt = [y for y in yt if not LIVE_RE.search(y.get('title', ''))]
    if tid not in ('balita', 'lokal'):
        yt = [y for y in yt if not POLITICS.search(y.get('title', '')) and not POLITICAL_NAMES.search(y.get('title', ''))]
    def kof(c):
        return re.sub(r'[^a-z0-9]', '', c['title'].lower())[:60] or c['url']

    seen = {kof(c) for c in cands}
    now = crawl.NOW
    extra = [e for e in extra if (e.get('video_id') or e.get('trust') == 'viral' or (len(e['title']) >= 20 and is_pinoy(e)))
             and (now - e['published']) <= dt.timedelta(hours=crawl.WEB_MAX_AGE_HOURS)]
    extra.sort(key=lambda c: (0 if c.get('trust') else 1, -c['published'].timestamp()))
    added = 0
    for e in extra:
        key = kof(e)
        if key in seen:
            continue
        seen.add(key)
        cands.append(e)
        added += 1
        if added >= EXTRA_MAX_PER_TOPIC:
            break
    log.append(f'EXTRA added {added} posts from the wider internet')
    return cands, yt, log


crawl.collect = collect_more

# Bago = NEW things (launches, openings, releases), not the daily news
crawl.TOPICS['bago']['feeds'] = [('Philstar Lifestyle', 'https://www.philstar.com/rss/lifestyle'),
                                 ('Inquirer Lifestyle', 'https://lifestyle.inquirer.net/feed'),
                                 ('GMA Lifestyle', 'https://data.gmanetwork.com/gno/rss/lifestyle/feed.xml'),
                                 ('Philstar Headlines', 'https://www.philstar.com/rss/headlines')]
HARD_NEWS = re.compile(r"pulis|police|patay|namatay|killed|shooting|barilin|arest|arrest|nabbed|suspect|bagyo|typhoon|lindol|"
                       r"earthquake|baha\b|flood|sunog|fire\b|dengue|ambush|clash|slay|kidnap|murder|rape|droga|drug|"
                       r"bomb|terror|oil price|gasoline|diesel|inflation|stock|peso|tax\b|budget|mining|coal|opec", re.I)
crawl.TOPICS['bago']['queries'] = ['bagong labas OR inilunsad OR bagong bukas Pilipinas',
                                   'new launch OR new release Philippines']
crawl.TOPICS['bago']['wq'] = ['bagong labas sa Pilipinas', 'bagong bukas sa Maynila']

NOT_FUNNY = re.compile(r"official trailer|soundtrack|\bost\b|full episode|podcast|main titles|gameplay|walkthrough|"
                       r"#gaming|helldivers|stock|earnings|lecture|sermon|bible|edging|audio|asmr", re.I)

# ---- diagnostics: why posts were dropped (goes into report.txt)
DIAG = {'no_picture': 0, 'off_topic': {}, 'haha': [], 'language': 0}
_good_image = crawl.good_image
_classify = crawl.classify


_enrich = crawl.enrich


def enrich2(c):
    c = _enrich(c)
    if not c.get('image') and 'news.google.com' not in c.get('url', '') and 'bing.com' not in c.get('url', ''):
        c['image'] = SENTINEL
    return c


crawl.enrich = enrich2
crawl.WEB_MAX_AGE_HOURS = 24 * 30


def good_image2(url):
    if url == SENTINEL:
        return True
    ok = _good_image(url)
    if not ok:
        DIAG['no_picture'] += 1
    return ok


def classify2(orig, c):
    # rule: no live broadcasts anywhere
    if LIVE_RE.search(c.get('title', '')) or re.match(r'\s*(live|\U0001F534)', c.get('title', ''), re.I):
        return None
    if generic_page(c):
        return None
    if c.get('video_id') and c.get('search') and not (c.get('pinoy_ok') or is_pinoy(c)):
        return None      # videos found by searching must be Pinoy
    if orig not in ('balita', 'lokal') and POLITICAL_NAMES.search(c.get('title', '')):
        return 'balita' if orig == 'bago' else None
    if orig not in ('balita', 'lokal') and POLITICS.search(c.get('title', '') + ' ' + c.get('desc', '')):
        # politics and government news live in Balita only. Never in the fun columns.
        if orig in ('haha', 'viral', 'uso', 'pagibig', 'libangan', 'chika', 'pagkain', 'sports', 'tekno'):
            return None
        return 'balita'
    if orig == 'bago' and HARD_NEWS.search(c.get('title', '')):
        return 'balita'
    if re.search(r'chords|guitar tabs|lyrics &', c.get('title', ''), re.I):
        return None
    if not lang_ok(c):
        DIAG['language'] += 1
        return None
    if orig == 'viral':
        if LIVE_RE.search(c.get('title', '')) or NEWSY.search(c.get('title', '') + ' ' + c.get('desc', '')):
            return None
        text = c.get('title', '') + ' ' + c.get('desc', '')
        if not (c.get('pinoy_ok') or is_pinoy(c)):
            return None
        if c.get('trust') == 'viral' or VIRAL_RE.search(text):
            return 'viral'
        return None
    if orig == 'haha':
        if NOT_FUNNY.search(c.get('title', '')) or not is_pinoy(c):
            return None
    if orig == 'haha' and c.get('trust') == 'haha' and not crawl.SERIOUS.search(c['title']):
        return 'haha'
    r = _classify(orig, c)
    if r is None:
        DIAG['off_topic'][orig] = DIAG['off_topic'].get(orig, 0) + 1
    if orig == 'haha' and len(DIAG['haha']) < 25:
        DIAG['haha'].append('HAHA-CHECK %s | from=%s | result=%s | %s' % (
            'web' if c.get('web') else 'feed', c.get('source', '')[:20], r, c['title'][:60]))
    return r


crawl.good_image = good_image2
crawl.classify = classify2
_real_exit = os._exit


def exit_with_diag(code):
    print()
    print('=== WHY POSTS WERE DROPPED ===')
    try:
        path = sys.argv[1] if len(sys.argv) > 1 else 'out/posts.json'
        data = json.load(open(path, encoding='utf-8'))
        for p in data['posts']:
            if p.get('image') == SENTINEL:
                p['image'] = ''
        json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    except Exception as e:
        print('could not clean pictures:', e)
    print('no picture:', DIAG['no_picture'])
    print('not Tagalog or English:', DIAG['language'])
    print('off topic per column:', DIAG['off_topic'])
    for line in DIAG['haha']:
        print(line)
    sys.stdout.flush()
    _real_exit(code)


os._exit = exit_with_diag


class Tee:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        self.f = open(path, 'w', encoding='utf-8')
        self.o = sys.__stdout__

    def write(self, s):
        self.o.write(s)
        self.f.write(s)
        self.f.flush()

    def flush(self):
        self.o.flush()
        self.f.flush()


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'out/posts.json'
    sys.stdout = Tee(os.path.join(os.path.dirname(out) or '.', 'report.txt'))
    crawl.main(out)
