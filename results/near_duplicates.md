# Near-duplicate check (CLIP cosine > 0.97)

- Videos compared: 4,500 (train 3,136, val 683, test 681)
- Near-duplicate pairs: 7 (in 7 groups)

| Pair kind | Pairs |
| --- | --- |
| train-train | 6 |
| train-val | 0 |
| train-test | 0 |
| val-val | 0 |
| val-test | 1 |
| test-test | 0 |

STOP rule (cross-split pairs touching a split must be at most 1% of its videos):

- val: 1 pair(s), limit 6.8 -> ok
- test: 1 pair(s), limit 6.8 -> ok

Left out of evaluation everywhere (via load_splits): 1 video(s).

| Id | split | pair kind | cosine |
| --- | --- | --- | --- |
| 40a5df9aff406093ac04f4f3a85d67b3 | test | val-test | 0.9835 |
