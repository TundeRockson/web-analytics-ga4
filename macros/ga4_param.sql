{# One value out of GA4's event_params list, by key and type (string, int or double). #}
{% macro ga4_param(key, type='string') %}
    list_filter(event_params, lambda p: p.key = '{{ key }}')[1].value.{{ type }}_value
{% endmacro %}
