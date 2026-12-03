{#
  Custom generic test: the pair (col_a, col_b) must be unique, i.e. the table's grain holds.
  Returns every pair that appears more than once.
#}
{% test unique_pair(model, col_a, col_b) %}
select {{ col_a }}, {{ col_b }}, count(*) as n
from {{ model }}
group by {{ col_a }}, {{ col_b }}
having count(*) > 1
{% endtest %}
