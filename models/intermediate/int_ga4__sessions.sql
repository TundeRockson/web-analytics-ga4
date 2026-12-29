-- Events rolled up to sessions, the way GA4 counts them.
-- A session's source is the first one GA4 collected in it; a session with none is direct.
-- Grain: one row per session.

with

-- imports

events as (

    select * from {{ ref('stg_ga4__events') }}

),

page_views as (

    select * from {{ ref('int_ga4__page_views') }}

),

landing_pages as (

    select session_key, page_path, page_title
    from page_views
    where is_entrance

),

page_totals as (

    select
        session_key,
        count(*) as page_views,
        sum(engagement_seconds) as engagement_seconds
    from page_views
    group by 1

),

rolled_up as (

    select
        session_key,
        any_value(user_pseudo_id) as user_pseudo_id,
        any_value(stream_id) as stream_id,
        min(event_at) as session_start_at,
        max(event_at) as session_end_at,
        max(ga_session_number) as ga_session_number,
        bool_or(is_session_engaged) as is_engaged,
        bool_or(event_name = 'first_visit') as is_new_user,
        arg_min(device_category, event_at) as device_category,
        arg_min(operating_system, event_at) as operating_system,
        arg_min(browser, event_at) as browser,
        arg_min(country, event_at) as country,
        -- the first source GA4 collected in the session
        arg_min(collected_source, event_at) filter (where collected_source is not null) as collected_source,
        arg_min(collected_medium, event_at) filter (where collected_source is not null) as collected_medium,
        arg_min(collected_campaign, event_at) filter (where collected_source is not null) as collected_campaign,
        count_if(event_name = 'sign_up') as sign_ups,
        count_if(event_name = 'form_submit') as event_registrations,
        count_if(event_name = 'file_download') as downloads,
        count(*) as events
    from events
    group by 1

),

final as (

    select
        rolled_up.*,
        rolled_up.session_start_at::date as session_date,
        coalesce(rolled_up.collected_source, '(direct)') as session_source,
        coalesce(rolled_up.collected_medium, case when rolled_up.collected_source is null then '(none)' else '(not set)' end) as session_medium,
        -- one spelling per campaign: lower case, words split by single spaces
        nullif(trim(regexp_replace(lower(rolled_up.collected_campaign), '[_+-]+|\s+', ' ', 'g')), '') as session_campaign,
        landing_pages.page_path as landing_page_path,
        landing_pages.page_title as landing_page_title,
        coalesce(page_totals.page_views, 0) as page_views,
        coalesce(page_totals.engagement_seconds, 0) as engagement_seconds
    from rolled_up
    left join landing_pages
        on landing_pages.session_key = rolled_up.session_key
    left join page_totals
        on page_totals.session_key = rolled_up.session_key

)

select * from final
