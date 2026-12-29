"""Generate a synthetic Google Analytics 4 export for Company A, a placeholder professional association.

Company A runs three websites on one GA4 property: the main site, a member portal and a learning hub.
The files copy the shape of GA4's BigQuery export: one file per day (events_YYYYMMDD), one row per
event, and the details packed into nested records and a list of key and value pairs (event_params).

It also plants what real GA4 data brings with it:

* sessions that start before midnight and end after it, so they span two daily files
* the same event exported twice
* page addresses with tracking parameters, mixed case and trailing slashes
* campaign names typed three different ways for the same campaign
* sessions with no source at all, and sources GA4 can't place in a channel
* bot traffic from a few countries: one page, no engagement, all direct

Nothing here comes from a real organization or real visitors.
Run: python scripts/generate_data.py  (writes parquet files to data/raw/ga4/)
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

SEED = 20261230
START, END = date(2024, 7, 1), date(2026, 12, 28)
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "ga4"
rng = np.random.default_rng(SEED)

STREAMS = {
    "4100001": ("www.companya.example", 0.68, 0.33),    # hostname, share of visits, chance a visitor returns
    "4100002": ("members.companya.example", 0.21, 0.72),
    "4100003": ("learn.companya.example", 0.11, 0.48),
}
COUNTRIES = {  # country: (continent, weight)
    "United States": ("Americas", 34), "Canada": ("Americas", 5), "Brazil": ("Americas", 3), "Mexico": ("Americas", 3),
    "Colombia": ("Americas", 1.5), "United Kingdom": ("Europe", 7), "France": ("Europe", 4), "Germany": ("Europe", 4),
    "Spain": ("Europe", 2), "Netherlands": ("Europe", 1.5), "Nigeria": ("Africa", 3), "South Africa": ("Africa", 2),
    "Kenya": ("Africa", 1), "United Arab Emirates": ("Asia", 2), "Saudi Arabia": ("Asia", 1.5), "India": ("Asia", 7),
    "China": ("Asia", 3), "Australia": ("Oceania", 3), "Japan": ("Asia", 2), "Singapore": ("Asia", 2),
    "Philippines": ("Asia", 2), "Hong Kong": ("Asia", 1.5), "South Korea": ("Asia", 1.5), "Malaysia": ("Asia", 1),
    "(not set)": ("(not set)", 0.5),
}
BOT_COUNTRIES = ["China", "Singapore", "Hong Kong"]
DEVICES = [("desktop", "Windows", 0.44), ("desktop", "Macintosh", 0.18), ("mobile", "iOS", 0.2),
           ("mobile", "Android", 0.15), ("tablet", "iOS", 0.03)]
BROWSERS = ["Chrome", "Safari", "Edge", "Firefox"]

# channel: (source, medium, weight for a new visitor, weight for a returning one, chance the session is engaged)
SOURCES = [
    ("Organic Search", "google", "organic", 34, 16, 0.63), ("Organic Search", "bing", "organic", 4, 2, 0.6),
    ("Direct", None, None, 18, 40, 0.57), ("Email", "newsletter", "email", 4, 14, 0.72),
    ("Organic Social", "linkedin.com", "referral", 6, 4, 0.46), ("Organic Social", "facebook.com", "referral", 1.5, 1, 0.4),
    ("Paid Social", "linkedin", "paid_social", 6, 1.5, 0.33), ("Paid Search", "google", "cpc", 5, 1.5, 0.52),
    ("Referral", "partner-news.example", "referral", 4, 3, 0.64), ("Referral", "university-portal.example", "referral", 3, 4, 0.66),
    ("Referral", "chatgpt.com", "referral", 1.5, 1, 0.7),
    ("Unassigned", "event_badge", "print", 1.2, 0.6, 0.55), ("Unassigned", "qr", None, 0.8, 0.4, 0.5),
]
CAMPAIGNS = {
    "paid_social": ["Spring Webinar Series", "Annual Congress Early Bird", "Membership Drive"],
    "cpc": ["Brand Search", "Membership Drive"],
    "print": ["Annual Congress Badge"],
}
CONTENT_TYPES = [("article", 0.55), ("report", 0.12), ("podcast", 0.1), ("video", 0.13), ("briefing", 0.1)]


def styled(name):
    # the same campaign typed three ways
    style = rng.integers(0, 3)
    if style == 0:
        return name
    if style == 1:
        return name.lower().replace(" ", "_")
    return name.upper().replace(" ", "-")


def build_pages():
    pages = {"4100001": [], "4100002": [], "4100003": []}
    main = pages["4100001"]
    for path, title, weight in [("/", "Home", 30), ("/about", "About", 4), ("/membership", "Membership", 8),
                                ("/membership/join", "Join", 6), ("/events", "Events", 7), ("/insights", "Insights", 9),
                                ("/contact", "Contact", 2)]:
        main.append((path, title, weight, START))
    for k in range(1, 25):
        main.append((f"/events/event-{k:02d}", f"Event {k:02d}", 1.2, START))
    n = 0
    for month_start in (date(2022 + (m + 6) // 12, (m + 6) % 12 + 1, 1) for m in range(54)):
        if month_start > END:
            break
        for _ in range(int(rng.integers(8, 15))):
            n += 1
            ctype = rng.choice([c for c, _ in CONTENT_TYPES], p=[w for _, w in CONTENT_TYPES])
            published = month_start + timedelta(days=int(rng.integers(0, 27)))
            weight = float(min(rng.pareto(2.2), 6) + 0.3) * 0.06
            main.append((f"/insights/{ctype}s/{ctype}-{n:04d}", f"{ctype.title()} {n:04d}", weight, published))
    portal = pages["4100002"]
    for path, title, weight in [("/login", "Sign in", 30), ("/dashboard", "My dashboard", 22), ("/profile", "My profile", 8),
                                ("/directory", "Member directory", 9), ("/invoices", "Invoices", 6)]:
        portal.append((path, title, weight, START))
    for k in range(1, 31):
        portal.append((f"/resources/resource-{k:02d}", f"Resource {k:02d}", 1.0, START))
    learn = pages["4100003"]
    for path, title, weight in [("/", "Learning hub", 20), ("/courses", "Courses", 10), ("/certificates", "Certificates", 4)]:
        learn.append((path, title, weight, START))
    for k in range(1, 41):
        learn.append((f"/courses/course-{k:02d}", f"Course {k:02d}", 1.3, START))
    for k in range(1, 21):
        learn.append((f"/webinars/webinar-{k:02d}", f"Webinar {k:02d}", 1.0, START))
    return pages


PAGES = build_pages()
MONTH_FACTOR = {7: 0.8, 8: 0.85, 9: 1.0, 10: 1.15, 11: 1.0, 12: 0.72, 1: 0.95, 2: 1.1, 3: 1.2, 4: 1.15, 5: 1.0, 6: 0.88}
country_names = list(COUNTRIES)
country_p = np.array([COUNTRIES[c][1] for c in country_names], dtype=float)
country_p /= country_p.sum()
HOURS = np.array([1, 1, 1, 1, 1, 2, 3, 5, 7, 8, 8, 8, 7, 7, 7, 7, 6, 5, 4, 3, 3, 2, 2, 1.5])
HOURS = HOURS / HOURS.sum()
users = {s: [] for s in STREAMS}
user_count = [0]
events = {}  # event_date string -> list of rows


def pick_page(stream, day, landing_channel=None):
    pool = [p for p in PAGES[stream] if p[3] <= day]
    weights = np.array([p[2] for p in pool], dtype=float)
    if stream == "4100001" and landing_channel in ("Organic Search", "Organic Social", "Referral", "Email"):
        weights = np.array([w * (3.5 if p[0].startswith("/insights/") else 1) for p, w in zip(pool, weights)])
        # newer content gets more of its traffic early
        age = np.array([(day - p[3]).days for p in pool])
        weights = weights * np.where(np.char.startswith(np.array([p[0] for p in pool]), "/insights/"),
                                     1 + 2.5 * np.exp(-age / 45), 1)
    return pool[int(rng.choice(len(pool), p=weights / weights.sum()))]


def messy_location(host, path, campaign_query):
    if rng.random() < 0.05:
        path = path.upper() if rng.random() < 0.5 else path.title()
    if path != "/" and rng.random() < 0.15:
        path += "/"
    url = f"https://{host}{path}"
    if campaign_query:
        url += "?" + campaign_query
    elif rng.random() < 0.04:
        url += "?fbclid=" + "".join(rng.choice(list("abcdef0123456789"), 12))
    return url


def param(key, string=None, integer=None, double=None):
    return {"key": key, "value": {"string_value": string, "int_value": integer, "float_value": None, "double_value": double}}


def micros(dt):
    return int(dt.replace(tzinfo=timezone.utc).timestamp() * 1_000_000)


def add_event(ts, name, params, user, stream, collected, seq):
    row = {
        "event_date": ts.strftime("%Y%m%d"), "event_timestamp": micros(ts), "event_name": name,
        "event_params": params, "event_previous_timestamp": None, "event_bundle_sequence_id": seq,
        "user_pseudo_id": user["id"], "user_first_touch_timestamp": user["first_touch"],
        "user_properties": [],
        "device": {"category": user["device"], "mobile_brand_name": None, "operating_system": user["os"],
                   "language": "en-us", "web_info": {"browser": user["browser"], "browser_version": None,
                                                     "hostname": STREAMS[stream][0]}},
        "geo": {"continent": COUNTRIES[user["country"]][0], "sub_continent": None, "country": user["country"],
                "region": None, "city": None, "metro": "(not set)"},
        "traffic_source": user["first_source"],
        "collected_traffic_source": collected,
        "stream_id": stream, "platform": "WEB", "is_active_user": True,
    }
    events.setdefault(row["event_date"], []).append(row)
    if rng.random() < 0.003:
        events[row["event_date"]].append(dict(row))  # exported twice


def new_user(day, stream, country=None, device=None):
    user_count[0] += 1
    d = DEVICES[int(rng.choice(len(DEVICES), p=[x[2] for x in DEVICES]))] if device is None else device
    first_touch = micros(datetime.combine(day, datetime.min.time()) + timedelta(seconds=int(rng.integers(0, 86400))))
    return {"id": f"{int(rng.integers(10**8, 10**9))}.{first_touch // 1_000_000}", "first_touch": first_touch,
            "country": country or country_names[int(rng.choice(len(country_names), p=country_p))],
            "device": d[0], "os": d[1], "browser": BROWSERS[int(rng.integers(0, 4))] if d[1] != "iOS" else "Safari",
            "first_source": None, "sessions": 0, "stream": stream}


def session(day, stream, user, channel_row, bot=False):
    channel, source, medium, *_ , engage_p = channel_row
    user["sessions"] += 1
    session_id = int(rng.integers(10**9, 2 * 10**9))
    hour = rng.choice(24, p=HOURS)
    ts = datetime.combine(day, datetime.min.time()) + timedelta(hours=int(hour), seconds=int(rng.integers(0, 3600)))
    campaign = None
    if medium == "email":
        campaign = f"Newsletter {day:%B %Y}"
    elif medium in CAMPAIGNS:
        campaign = CAMPAIGNS[medium][int(rng.integers(0, len(CAMPAIGNS[medium])))]
    if campaign:
        campaign = styled(campaign)
    collected = None
    query = None
    if source is not None:
        collected = {"manual_campaign_name": campaign, "manual_source": source, "manual_medium": medium,
                     "gclid": "Cj0K" + str(int(rng.integers(10**8, 10**9))) if medium == "cpc" else None}
        if medium in ("email", "paid_social", "cpc", "print"):
            query = f"utm_source={source}&utm_medium={medium}" + (f"&utm_campaign={campaign.replace(' ', '+')}" if campaign else "")
    if user["first_source"] is None:
        user["first_source"] = {"name": campaign or {None: "(direct)", "organic": "(organic)"}.get(medium, "(referral)"),
                                "medium": medium or "(none)", "source": source or "(direct)"}
    engaged = (not bot) and rng.random() < engage_p
    n_pages = 1 if not engaged else int(min(14, 1 + rng.geometric(0.38)))
    seq = int(rng.integers(1, 10**6))
    base = [param("ga_session_id", integer=session_id), param("ga_session_number", integer=user["sessions"])]
    if engaged:
        base.append(param("session_engaged", string="1"))
    host = STREAMS[stream][0]
    if user["sessions"] == 1:
        add_event(ts, "first_visit", list(base), user, stream, collected, seq)
    add_event(ts, "session_start", list(base), user, stream, collected, seq)
    referrer = None
    for i in range(n_pages):
        page = pick_page(stream, day, channel if i == 0 else None)
        location = messy_location(host, page[0], query if i == 0 else None)
        params = base + [param("page_location", string=location), param("page_title", string=f"{page[1]} | Company A"),
                         param("page_referrer", string=referrer)]
        add_event(ts, "page_view", params, user, stream, collected if i == 0 else None, seq)
        if bot:
            seconds = 0.0
        elif not engaged:
            seconds = float(rng.uniform(0, 9))
        else:
            seconds = float(rng.lognormal(3.4, 0.9)) * (1.8 if "/insights/reports/" in page[0] or "/courses/" in page[0] else 1)
            seconds = min(seconds, 1800)
        if seconds > 0:
            t = ts + timedelta(seconds=seconds)
            if seconds > 25 and rng.random() < 0.6:
                add_event(ts + timedelta(seconds=seconds * 0.7), "scroll", base + [param("percent_scrolled", integer=90),
                          param("page_location", string=location)], user, stream, None, seq)
            if "/insights/reports/" in page[0] and rng.random() < 0.25:
                add_event(t - timedelta(seconds=1), "file_download", base + [param("page_location", string=location),
                          param("file_extension", string="pdf")], user, stream, None, seq)
            add_event(t, "user_engagement", base + [param("engagement_time_msec", integer=int(seconds * 1000)),
                      param("page_location", string=location)], user, stream, None, seq)
            ts = t + timedelta(seconds=float(rng.uniform(0.5, 3)))
        referrer = location
        if page[0] == "/membership/join" and engaged and rng.random() < 0.4:
            add_event(ts, "sign_up", base + [param("page_location", string=location), param("method", string="form")],
                      user, stream, None, seq)
        if page[0].startswith(("/events/event-", "/webinars/")) and engaged and rng.random() < 0.12:
            add_event(ts, "form_submit", base + [param("page_location", string=location),
                      param("form_name", string="registration")], user, stream, None, seq)


def run():
    day = START
    while day <= END:
        years = (day - START).days / 365
        level = 92 * (1 + 0.14 * years) * (0.55 if day.weekday() >= 5 else 1.0) * MONTH_FACTOR[day.month]
        # a newsletter goes out on the first Tuesday of each month
        newsletter_day = day.weekday() == 1 and day.day <= 7
        n = int(rng.poisson(level * rng.lognormal(0, 0.1)))
        for _ in range(n):
            stream = list(STREAMS)[int(rng.choice(3, p=[v[1] for v in STREAMS.values()]))]
            pool = users[stream]
            returning = bool(pool) and rng.random() < STREAMS[stream][2]
            user = pool[int(rng.integers(max(0, len(pool) - 4000), len(pool)))] if returning else new_user(day, stream)
            if not returning:
                pool.append(user)
            w = np.array([r[4] if returning else r[3] for r in SOURCES], dtype=float)
            if newsletter_day:
                w[[i for i, r in enumerate(SOURCES) if r[2] == "email"][0]] *= 6
            if stream == "4100002":
                w[[i for i, r in enumerate(SOURCES) if r[0] == "Direct"][0]] *= 2.5
            row = SOURCES[int(rng.choice(len(SOURCES), p=w / w.sum()))]
            session(day, stream, user, row)
        # bots arrive from early 2025 on, one page each, always direct
        if day >= date(2025, 2, 1):
            for _ in range(int(rng.poisson(14 if day < date(2025, 9, 1) else 8))):
                user = new_user(day, "4100001", country=BOT_COUNTRIES[int(rng.integers(0, 3))],
                                device=("desktop", "Windows", 0))
                session(day, "4100001", user, SOURCES[2], bot=True)
        day += timedelta(days=1)


def write():
    value = pa.struct([("string_value", pa.string()), ("int_value", pa.int64()),
                       ("float_value", pa.float64()), ("double_value", pa.float64())])
    kv = pa.list_(pa.struct([("key", pa.string()), ("value", value)]))
    schema = pa.schema([
        ("event_date", pa.string()), ("event_timestamp", pa.int64()), ("event_name", pa.string()),
        ("event_params", kv), ("event_previous_timestamp", pa.int64()), ("event_bundle_sequence_id", pa.int64()),
        ("user_pseudo_id", pa.string()), ("user_first_touch_timestamp", pa.int64()), ("user_properties", kv),
        ("device", pa.struct([("category", pa.string()), ("mobile_brand_name", pa.string()),
                              ("operating_system", pa.string()), ("language", pa.string()),
                              ("web_info", pa.struct([("browser", pa.string()), ("browser_version", pa.string()),
                                                      ("hostname", pa.string())]))])),
        ("geo", pa.struct([(k, pa.string()) for k in ("continent", "sub_continent", "country", "region", "city", "metro")])),
        ("traffic_source", pa.struct([("name", pa.string()), ("medium", pa.string()), ("source", pa.string())])),
        ("collected_traffic_source", pa.struct([("manual_campaign_name", pa.string()), ("manual_source", pa.string()),
                                                ("manual_medium", pa.string()), ("gclid", pa.string())])),
        ("stream_id", pa.string()), ("platform", pa.string()), ("is_active_user", pa.bool_()),
    ])
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("events_*.parquet"):
        old.unlink()
    total = 0
    for event_date in sorted(events):
        rows = sorted(events[event_date], key=lambda r: (r["event_timestamp"], r["user_pseudo_id"], r["event_name"]))
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), OUT / f"events_{event_date}.parquet")
        total += len(rows)
    print(f"{len(events)} daily files, {total:,} events, {user_count[0]:,} visitors")


if __name__ == "__main__":
    run()
    write()
