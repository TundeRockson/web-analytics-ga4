-- Engagement time credited to page views adds up to exactly what GA4 recorded on user_engagement events.
-- Returns a row if the totals differ by more than a rounding error.

with

recorded as (

    select sum(engagement_time_msec) / 1000.0 as seconds
    from {{ ref('stg_ga4__events') }}
    where event_name = 'user_engagement'

),

credited as (

    select sum(engagement_seconds) as seconds
    from {{ ref('fct_ga4__page_views') }}

)

select *
from recorded, credited
where abs(recorded.seconds - credited.seconds) > 0.01
