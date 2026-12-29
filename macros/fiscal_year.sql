{# Fiscal years run July to June and are named for the year they end: FY2026 is July 2025 to June 2026. #}
{% macro fiscal_year(date_column) %}
    (extract(year from {{ date_column }}) + (extract(month from {{ date_column }}) >= 7)::int)::int
{% endmacro %}
