-- Every page that was viewed, with its latest title and when it was first and last seen.
-- Grain: one row per website and page path.

with

-- imports

page_views as (

    select * from {{ ref('fct_ga4__page_views') }}

),

final as (

    select
        website,
        page_path,
        arg_max(page_title, view_date) as page_title,
        any_value(site_section) as site_section,
        any_value(content_type) as content_type,
        min(view_date) as first_viewed_date,
        max(view_date) as last_viewed_date,
        count(*) as lifetime_page_views
    from page_views
    group by 1, 2

)

select * from final
