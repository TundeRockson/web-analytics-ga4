-- Every session in the raw events reaches the sessions mart once, and every page view lands in a session.
-- Returns a row for each count that doesn't match.

with

event_sessions as (

    select count(distinct session_key) as sessions, count_if(event_name = 'page_view') as page_views
    from {{ ref('stg_ga4__events') }}

),

mart as (

    select count(*) as sessions, sum(page_views) as page_views
    from {{ ref('fct_ga4__sessions') }}

),

page_view_mart as (

    select count(*) as page_views
    from {{ ref('fct_ga4__page_views') }}

)

select *
from event_sessions, mart, page_view_mart
where event_sessions.sessions != mart.sessions
   or event_sessions.page_views != mart.page_views
   or mart.page_views != page_view_mart.page_views
