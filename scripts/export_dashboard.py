"""Export the dashboard's data to docs/data.json, through the MetricFlow semantic layer.

Every metric on the dashboard is queried with `mf query`, so it comes from the one definition in
models/semantic/. Only the bot flag list is read straight from its mart.
Run after `dbt build`: python scripts/export_dashboard.py
"""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
# the MetricFlow CLI installed next to this Python, so it matches the dbt it was installed with
MF = str(Path(sys.executable).with_name("mf")) if Path(sys.executable).with_name("mf").exists() else shutil.which("mf")
FY = "metric_time__fiscal_year"
SITE = "session__website"


def number(value):
    if value in ("", None):
        return None
    if len(value) == 19 and value[4] == "-" and value[10] == " ":
        return value[:7]  # a month, as YYYY-MM
    try:
        f = float(value)
    except ValueError:
        return value
    return int(f) if f.is_integer() and "." not in value else round(f, 3)


def mf(metrics, group_by, where=None, order=None):
    """Run one MetricFlow query and return its rows as dicts with short column names."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "result.csv"
        cmd = [MF, "query", "--metrics", ",".join(metrics), "--group-by", ",".join(group_by), "--csv", str(out)]
        if where:
            cmd += ["--where", where]
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if result.returncode:
            raise SystemExit(f"mf query failed: {' '.join(cmd)}\n{result.stdout[-2000:]}{result.stderr[-2000:]}")
        with out.open() as f:
            rows = [{k.split("__")[-1]: number(v) for k, v in row.items()} for row in csv.DictReader(f)]
    keys = order or [g.split("__")[-1] for g in group_by]
    return sorted(rows, key=lambda r: tuple(str(r.get(k)) for k in keys))


def by_site(metrics, group_by=(), where=None):
    """The same query per website and for all websites together (labelled 'All')."""
    per_site = mf(metrics, [FY, SITE, *group_by], where)
    together = [{**r, "website": "All"} for r in mf(metrics, [FY, *group_by], where)]
    return per_site + together


def dim(name):
    return "{{ Dimension('" + name + "') }}"


con = duckdb.connect(str(ROOT / "web_analytics.duckdb"), read_only=True)
flags = [dict(zip(("country", "region", "fiscal_year", "sessions", "engagement_rate"), r)) for r in con.execute("""
    select country, region, fiscal_year, sessions, round(engagement_rate, 4)
    from main.ga4_country_quality
    where is_likely_bot_traffic
    order by fiscal_year, country
""").fetchall()]
as_of = con.execute("select max(session_date) from main.fct_ga4__sessions").fetchone()[0].isoformat()
con.close()  # MetricFlow opens the database itself
flagged = sorted({f["country"] for f in flags})
not_flagged = dim("session__country") + " not in (" + ", ".join(f"'{c}'" for c in flagged) + ")" if flagged else None

core = ["sessions", "engaged_sessions", "engagement_rate", "users", "new_users", "avg_engagement_per_session", "key_events"]
insights = dim("page_view__content_type") + " is not null"

data = {
    "as_of": as_of,
    "totals": by_site(core + ["countries_reached"]),
    "page_views": mf(["page_views"], [FY, "page_view__page_website"]),
    "page_views_month": mf(["page_views"], ["metric_time__month", "page_view__page_website"]),
    "category_month": by_site(["sessions"], ["metric_time__month", "session__channel_category"]),
    "region_month": by_site(["engaged_sessions"], ["metric_time__month", "session__region"]),
    "channels": by_site(core, ["session__channel_group"]),
    "categories": by_site(["sessions", "engaged_sessions"], ["session__channel_category"]),
    "credited": by_site(["sessions"], ["session__is_credited_to_earlier_source"]),
    "devices": by_site(["sessions", "engaged_sessions"], ["session__device_category"]),
    "regions": by_site(core + ["countries_reached"], ["session__region"]),
    "regions_without_flagged": by_site(["sessions", "engaged_sessions", "engagement_rate"], ["session__region"], not_flagged),
    "countries": by_site(["sessions", "engaged_sessions", "engagement_rate", "new_users"], ["session__country", "session__region"]),
    "sources": by_site(["sessions", "engaged_sessions", "engagement_rate", "key_events"], ["session__source", "session__medium", "session__channel_group"]),
    "campaigns": by_site(["sessions", "engaged_sessions", "engagement_rate", "key_events"], ["session__campaign", "session__channel_group"],
                         dim("session__campaign") + " is not null"),
    "insights_month": mf(["page_views"], ["metric_time__month", "page_view__content_type"], insights),
    "insights_types": mf(["page_views", "pages_read", "time_per_view"], [FY, "page_view__content_type"], insights),
    "insights_totals": mf(["page_views", "pages_read", "time_per_view"], [FY], insights),
    "insights_pages": mf(["page_views", "time_per_view"], [FY, "page_view__page_path", "page_view__page_title", "page_view__content_type"], insights),
    "flags": flags,
}

# keep the long lists short: the dashboard shows the top 15 sources and campaigns and top 50 pages per view
def top(rows, keys, metric, n):
    groups = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in keys), []).append(r)
    kept = []
    for g in groups.values():
        kept += sorted(g, key=lambda r: (-(r[metric] or 0), str(r)))[:n]
    return kept

data["sources"] = top(data["sources"], ["fiscal_year", "website"], "sessions", 15)
data["campaigns"] = top(data["campaigns"], ["fiscal_year", "website"], "sessions", 15)
data["countries"] = top(data["countries"], ["fiscal_year", "website"], "engaged_sessions", 25)
data["insights_pages"] = top(data["insights_pages"], ["fiscal_year"], "page_views", 50)

out = ROOT / "docs" / "data.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(data, separators=(",", ":"), sort_keys=True))
print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB)")
