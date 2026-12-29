-- One row per GA4 event, with the nested fields unpacked and the parameters this project uses pulled out.
-- GA4 sometimes exports the same event twice; only the first copy is kept.
-- Grain: one row per event.

with

source as (

    select * from {{ source('ga4', 'events') }}

),

model_fields as (

    select
        -- ids
        md5(concat_ws('|', user_pseudo_id, event_timestamp, event_name, event_bundle_sequence_id,
                      to_json(event_params))) as event_key,
        user_pseudo_id,
        user_pseudo_id || '.' || {{ ga4_param('ga_session_id', 'int') }} as session_key,
        {{ ga4_param('ga_session_id', 'int') }} as ga_session_id,
        {{ ga4_param('ga_session_number', 'int') }} as ga_session_number,
        stream_id,

        -- strings
        event_name,
        {{ ga4_param('page_location') }} as page_location,
        -- lower case, no query string, no trailing slash
        regexp_replace(
            lower(regexp_extract({{ ga4_param('page_location') }}, '^https?://[^/]+(/[^?#]*)', 1)),
            '(.)/$', '\1'
        ) as page_path,
        regexp_replace({{ ga4_param('page_title') }}, ' \| Company A$', '') as page_title,
        {{ ga4_param('page_referrer') }} as page_referrer,
        coalesce({{ ga4_param('session_engaged') }} = '1', false) as is_session_engaged,
        device.category as device_category,
        device.operating_system,
        device.web_info.browser as browser,
        geo.country,
        geo.continent,
        collected_traffic_source.manual_source as collected_source,
        collected_traffic_source.manual_medium as collected_medium,
        collected_traffic_source.manual_campaign_name as collected_campaign,
        traffic_source.source as first_user_source,
        traffic_source.medium as first_user_medium,

        -- numerics
        {{ ga4_param('engagement_time_msec', 'int') }} as engagement_time_msec,
        {{ ga4_param('percent_scrolled', 'int') }} as percent_scrolled,

        -- timestamps
        make_timestamp(event_timestamp) as event_at,
        strptime(event_date, '%Y%m%d')::date as event_date,
        make_timestamp(user_first_touch_timestamp) as user_first_touch_at,

        -- the daily file it came from
        regexp_extract(filename, 'events_(\d{8})', 1) as table_suffix,
        event_params

    from source

),

deduplicated as (

    select *
    from model_fields
    qualify row_number() over (partition by event_key order by table_suffix) = 1

)

select * from deduplicated
