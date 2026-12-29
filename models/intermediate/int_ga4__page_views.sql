-- Each page view with the engagement time GA4 recorded on that page.
-- GA4 sends engagement time on later user_engagement events, so each one is credited to the page
-- view before it in the same session.
-- Grain: one row per page view.

with

-- imports

events as (

    select * from {{ ref('stg_ga4__events') }}

),

-- number the page views in each session; every event belongs to the latest page view before it
sequenced as (

    select
        *,
        sum(case when event_name = 'page_view' then 1 else 0 end) over (
            partition by session_key
            order by event_at, case when event_name = 'page_view' then 0 else 1 end, event_key
            rows between unbounded preceding and current row
        ) as page_number
    from events

),

engagement as (

    select
        session_key,
        page_number,
        -- exact decimals, so totals come out the same on every build
        (sum(engagement_time_msec) / 1000)::decimal(18, 3) as engagement_seconds,
        max(percent_scrolled) >= 90 as scrolled_to_end
    from sequenced
    where event_name in ('user_engagement', 'scroll')
    group by 1, 2

),

final as (

    select
        sequenced.event_key as page_view_key,
        sequenced.session_key,
        sequenced.user_pseudo_id,
        sequenced.stream_id,
        sequenced.event_at as viewed_at,
        sequenced.event_at::date as view_date,
        sequenced.page_number,
        sequenced.page_number = 1 as is_entrance,
        sequenced.page_path,
        sequenced.page_title,
        sequenced.page_location,
        coalesce(engagement.engagement_seconds, 0)::decimal(18, 3) as engagement_seconds,
        coalesce(engagement.scrolled_to_end, false) as scrolled_to_end
    from sequenced
    left join engagement
        on engagement.session_key = sequenced.session_key
       and engagement.page_number = sequenced.page_number
    where sequenced.event_name = 'page_view'

)

select * from final
