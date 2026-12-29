{# GA4's default channel group, from source, medium and campaign. Rules apply in GA4's order. #}
{% macro default_channel_group(source, medium, campaign) %}
    case
        when {{ source }} = '(direct)' and {{ medium }} in ('(none)', '(not set)') then 'Direct'
        when regexp_matches({{ medium }}, '^(.*cp.*|ppc|retargeting|paid.*)$')
             and regexp_matches({{ source }}, '(^|[^a-z])(facebook|instagram|linkedin|twitter|x\.com|t\.co|reddit|youtube|tiktok)')
            then 'Paid Social'
        when regexp_matches({{ medium }}, '^(.*cp.*|ppc|retargeting|paid.*)$')
             and regexp_matches({{ source }}, '(^|[^a-z])(google|bing|yahoo|duckduckgo|baidu|ecosia)')
            then 'Paid Search'
        when regexp_matches({{ medium }}, '^(.*cp.*|ppc|retargeting|paid.*)$') then 'Paid Other'
        when regexp_matches({{ source }}, '(^|[^a-z])(google|bing|yahoo|duckduckgo|baidu|ecosia)') or {{ medium }} = 'organic'
            then 'Organic Search'
        when regexp_matches({{ source }}, '(^|[^a-z])(facebook|instagram|linkedin|twitter|x\.com|t\.co|reddit|youtube|tiktok)')
             or {{ medium }} in ('social', 'social-network', 'social-media', 'sm', 'social network', 'social media')
            then 'Organic Social'
        when regexp_matches({{ source }} || ' ' || {{ medium }}, '(email|e-mail|e_mail|e mail|newsletter)') then 'Email'
        when {{ medium }} = 'affiliate' then 'Affiliates'
        when {{ medium }} = 'referral' then 'Referral'
        else 'Unassigned'
    end
{% endmacro %}
