{# The day the data runs up to, set in dbt_project.yml so builds are repeatable. #}
{% macro as_of_date() %}
    date '{{ var("as_of_date") }}'
{% endmacro %}
