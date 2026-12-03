{#
  By default dbt names a custom schema "<target schema>_<custom>", e.g. "main_staging".
  We want plain "staging" and "marts", which read better in SQL: marts.fct_video_engagement.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name else target.schema }}
{%- endmacro %}
