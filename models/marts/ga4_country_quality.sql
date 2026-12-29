-- How engaged each country's visits are, with a flag on countries whose traffic looks like bots:
-- real volume, almost no engagement. GA4 doesn't filter these, so reports should say so.
-- Grain: one row per country and fiscal year.

with

-- imports

sessions as (

    select * from {{ ref('fct_ga4__sessions') }}

),

by_country as (

    select
        country,
        region,
        fiscal_year,
        count(*) as sessions,
        count_if(is_engaged) as engaged_sessions,
        count_if(is_engaged) / count(*) as engagement_rate,
        count_if(page_views = 1 and engagement_seconds = 0) / count(*) as share_one_page_no_engagement
    from sessions
    group by 1, 2, 3

),

final as (

    select
        *,
        sessions >= 200 and engagement_rate < {{ var('bot_flag_engagement_rate') }} as is_likely_bot_traffic
    from by_country

)

select * from final
