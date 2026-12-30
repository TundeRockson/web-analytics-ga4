# Website analytics from the GA4 export, in dbt with a MetricFlow semantic layer

Google Analytics 4 exports raw events, one row each, with most of the detail packed into a nested list
of key and value pairs. This dbt project turns that export into sessions and page views that match how
GA4 itself counts them, then defines every metric once in a MetricFlow semantic layer, so every chart
reads the same number.

The [dashboard](https://tunderockson.github.io/web-analytics-ga4/) has four pages: website overview,
marketing and acquisition, audience and reach, and content.

[![Website analytics dashboard](docs/dashboard.png)](https://tunderockson.github.io/web-analytics-ga4/)

The data is synthetic. Company A is a made-up professional association with three websites on one GA4
property, and a seeded script writes 644,000 events over two and a half fiscal years into 911 daily files
in the shape of GA4's BigQuery export. That becomes about 89,700 sessions and 217,000 page views. There are
31 dbt tests plus `mf validate-configs`, and CI fails if the dashboard data is stale.

Worth a look: `int_ga4__session_attribution.sql` for GA4's attribution rule, `macros/default_channel_group.sql`
for the channel rules, `models/semantic/` for the metric definitions, and `scripts/export_dashboard.py`
for how the dashboard gets its numbers from MetricFlow.

Stack:

| | |
|---|---|
| Models | dbt Core on DuckDB, reading the daily parquet files directly through a source over a file glob |
| Semantic layer | MetricFlow: semantic models, simple and ratio metrics, a time spine with a fiscal year custom grain |
| SQL | nested structs and lists, lambda functions over arrays, `ignore nulls` window functions, regex, `qualify` |
| Python | numpy and pyarrow to write the nested export, the MetricFlow CLI for the dashboard data |
| Dashboard | Vega-Lite on GitHub Pages, with CI on GitHub Actions |

## What GA4 data makes hard

Each of these is in the synthetic export:

| Problem | How it's handled |
|---|---|
| Event details sit in a nested list of key and value pairs | One macro pulls a parameter by key and type with a lambda over the list |
| One file per day, and sessions cross midnight | The source reads every daily file; sessions are keyed on visitor and session id, not date |
| The same event exported twice | Events are hashed and the duplicate dropped in staging |
| Engagement time arrives on later events | Credited back to the page view before it; a test checks no second is lost or counted twice |
| Page addresses with tracking parameters, mixed case and trailing slashes | Normalized to one path per page |
| Campaign names typed three ways | Folded to one spelling |
| Return visits with no source | Credited to the visitor's last non-direct source within 90 days, as GA4's reports do |
| Sources GA4 can't place | Kept as Unassigned and reported, not hidden |
| Bot traffic: heavy volume, no engagement | Flagged by country in `ga4_country_quality` and called out on the dashboard, never silently removed |

## Models

```mermaid
flowchart LR
  raw[(GA4 export, events_YYYYMMDD)] --> stg[stg_ga4__events]
  stg --> pv[int_ga4__page_views]
  stg --> s[int_ga4__sessions]
  pv --> s
  s --> attr[int_ga4__session_attribution]
  s --> fs[fct_ga4__sessions]
  attr --> fs
  pv --> fpv[fct_ga4__page_views]
  fpv --> dim[dim_ga4__pages]
  fs --> cq[ga4_country_quality]
  fs --> sl{{semantic layer}}
  fpv --> sl
  spine[metricflow_time_spine] --> sl
  sl --> dash[dashboard]
```

**stg_ga4__events** flattens the device, geo and traffic source records, pulls the parameters this project
uses out of `event_params`, normalizes page paths and drops exact duplicates.

**int_ga4__page_views** numbers the page views in each session and credits engagement time and scroll
depth from the events that follow each one.

**int_ga4__sessions** rolls events up to sessions: first collected source, landing page, page views,
engagement, whether GA4 counts it as engaged, and key events.

**int_ga4__session_attribution** applies GA4's last non-direct click rule with a window function.

**fct_ga4__sessions** and **fct_ga4__page_views** are the two facts the semantic layer reads, with
website, fiscal year, GA4's default channel group and region added.

**ga4_country_quality** flags countries whose traffic looks like bots: real volume, an engagement rate far
under the rest.

**metricflow_time_spine** carries the fiscal year (July to June) as a custom grain, so any metric can be
grouped by `metric_time__fiscal_year`.

## The semantic layer

`models/semantic/` defines two semantic models and 14 metrics, among them sessions, engaged sessions,
engagement rate, users, new users, average engagement per session, key events, page views, pages read and
time per view. Ratios are defined as ratios, so an engagement rate is always engaged sessions over sessions
for whatever slice is asked, rather than an average of averages.

The dashboard never queries the marts for a metric. `scripts/export_dashboard.py` asks MetricFlow, for
example:

```bash
mf query --metrics sessions,engagement_rate,users --group-by metric_time__fiscal_year,session__website
```

## Run it

Needs Python 3.10 or later. Everything runs locally on DuckDB, with no warehouse or credentials.

```bash
pip install -r requirements.txt
python scripts/generate_data.py      # writes data/raw/ga4/events_*.parquet
export DBT_PROFILES_DIR=.
dbt build
mf validate-configs
python scripts/export_dashboard.py   # refreshes docs/data.json through MetricFlow
```

To view the dashboard locally, serve the docs folder (`python -m http.server -d docs`) and open
http://localhost:8000.

## About

Built by Tunde Rockson. I'm a data analyst/analytics engineer working in dbt, SQL and PostgreSQL.
Also see [membership-lifecycle](https://github.com/TundeRockson/membership-lifecycle),
[crm-migration-merge](https://github.com/TundeRockson/crm-migration-merge) and
[registration-pacing](https://github.com/TundeRockson/registration-pacing).
[LinkedIn](https://www.linkedin.com/in/akintunderockson/) · [GitHub](https://github.com/TundeRockson)

© 2026 Akintunde Rockson. All rights reserved. You're welcome to read and run this code; please ask before reusing it.
