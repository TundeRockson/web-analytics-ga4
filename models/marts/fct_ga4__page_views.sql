-- Every page view with its page, section and content type. The semantic layer's page views model.
-- Grain: one row per page view.

with

-- imports

page_views as (

    select * from {{ ref('int_ga4__page_views') }}

),

streams as (

    select * from {{ ref('ga4_streams') }}

),

final as (

    select
        page_views.page_view_key,
        page_views.session_key,
        streams.website_name as website,
        page_views.view_date,
        {{ fiscal_year('page_views.view_date') }} as fiscal_year,
        page_views.page_path,
        page_views.page_title,
        coalesce(nullif(split_part(page_views.page_path, '/', 2), ''), 'home') as site_section,
        -- Insights pages are filed by type: /insights/articles/article-0123
        case when page_views.page_path like '/insights/%/%'
             then regexp_extract(page_views.page_path, '^/insights/([a-z]+)s/', 1) end as content_type,
        page_views.is_entrance,
        page_views.engagement_seconds,
        page_views.scrolled_to_end
    from page_views
    inner join streams
        on streams.stream_id = page_views.stream_id

)

select * from final
