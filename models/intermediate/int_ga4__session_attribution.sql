-- GA4's last non-direct click: a direct session inherits the user's most recent non-direct source,
-- if one came within the lookback window. Sessions that arrived with a source keep it.
-- Grain: one row per session.

with

-- imports

sessions as (

    select * from {{ ref('int_ga4__sessions') }}

),

with_previous as (

    select
        session_key,
        session_start_at,
        session_source,
        session_medium,
        session_campaign,
        session_source = '(direct)' as arrived_direct,
        -- the user's latest earlier session that arrived with a source
        last_value(case when session_source != '(direct)' then session_source end ignore nulls) over earlier as previous_source,
        last_value(case when session_source != '(direct)' then session_medium end ignore nulls) over earlier as previous_medium,
        last_value(case when session_source != '(direct)' then session_campaign end ignore nulls) over earlier as previous_campaign,
        last_value(case when session_source != '(direct)' then session_start_at end ignore nulls) over earlier as previous_at
    from sessions
    window earlier as (
        partition by user_pseudo_id
        order by session_start_at, session_key
        rows between unbounded preceding and 1 preceding
    )

),

final as (

    select
        session_key,
        arrived_direct,
        arrived_direct
            and previous_at >= session_start_at - interval ({{ var('attribution_lookback_days') }}) day
            as is_credited_to_earlier_source,
        case when arrived_direct and previous_at >= session_start_at - interval ({{ var('attribution_lookback_days') }}) day
             then previous_source else session_source end as source,
        case when arrived_direct and previous_at >= session_start_at - interval ({{ var('attribution_lookback_days') }}) day
             then previous_medium else session_medium end as medium,
        case when arrived_direct and previous_at >= session_start_at - interval ({{ var('attribution_lookback_days') }}) day
             then previous_campaign else session_campaign end as campaign
    from with_previous

)

select * from final
