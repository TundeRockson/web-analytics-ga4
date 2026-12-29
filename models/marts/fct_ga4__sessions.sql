-- Every session with its website, channel, place, device and outcome. The semantic layer's sessions model.
-- Grain: one row per session.

with

-- imports

sessions as (

    select * from {{ ref('int_ga4__sessions') }}

),

attribution as (

    select * from {{ ref('int_ga4__session_attribution') }}

),

streams as (

    select * from {{ ref('ga4_streams') }}

),

country_regions as (

    select * from {{ ref('country_regions') }}

),

final as (

    select
        sessions.session_key,
        sessions.user_pseudo_id,
        streams.website_name as website,
        sessions.session_date,
        {{ fiscal_year('sessions.session_date') }} as fiscal_year,
        sessions.session_start_at,
        sessions.ga_session_number,

        -- how they arrived
        attribution.source,
        attribution.medium,
        attribution.campaign,
        {{ default_channel_group('attribution.source', 'attribution.medium', 'attribution.campaign') }} as channel_group,
        case
            when {{ default_channel_group('attribution.source', 'attribution.medium', 'attribution.campaign') }}
                 in ('Paid Search', 'Paid Social', 'Paid Other') then 'Paid'
            when {{ default_channel_group('attribution.source', 'attribution.medium', 'attribution.campaign') }}
                 in ('Direct', 'Unassigned') then 'Direct and unassigned'
            else 'Earned'
        end as channel_category,
        attribution.is_credited_to_earlier_source,
        sessions.landing_page_path,
        sessions.landing_page_title,

        -- who and where
        sessions.device_category,
        sessions.operating_system,
        sessions.browser,
        sessions.country,
        coalesce(country_regions.region, 'Other / Unknown') as region,
        sessions.is_new_user,

        -- what happened
        sessions.is_engaged,
        sessions.page_views,
        sessions.engagement_seconds,
        sessions.sign_ups,
        sessions.event_registrations,
        sessions.downloads,
        sessions.sign_ups + sessions.event_registrations as key_events
    from sessions
    inner join attribution
        on attribution.session_key = sessions.session_key
    inner join streams
        on streams.stream_id = sessions.stream_id
    left join country_regions
        on country_regions.country = sessions.country

)

select * from final
