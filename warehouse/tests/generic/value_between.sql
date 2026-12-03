{#
  Custom generic test: every value of a column must lie between min_value and max_value.
  A dbt test is just a query that returns the rows that BREAK the rule.
  0 rows returned = test passes.
  Usage in a .yml file:
      - value_between: {min_value: 0, max_value: 1}
#}
{% test value_between(model, column_name, min_value, max_value) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} < {{ min_value }}
   or {{ column_name }} > {{ max_value }}
{% endtest %}
