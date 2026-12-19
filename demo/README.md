# Demo: sample inputs and outputs

`sample_inputs.txt` lists the Spider question IDs used in the presentation. For each one, `outputs/example_<ID>.txt` shows the question, reference SQL and its result, then the four pipeline stages (schema links, route, draft and final SQL) and the result for the low and medium reasoning-effort settings.

| ID | What to show |
| ---: | --- |
| 12 | Both settings find the same three songs using an average inside a query. |
| 239 | All three results are empty. `python3 src/paper_analysis.py` reveals the join error. |
| 439 | The best rank is 1. Medium uses MIN and low uses MAX. |
| 882 | Including students with zero friends changes the output from 14 rows to 16. |
| 897 | Low's review changes how friendships are counted and removes two names. |
| 114 | A capital letter in 'France' changes the count from three to zero. |
| 125 | Review changes a list of car IDs to a count of 281 at medium effort. |
| 992 | Two different SQL statements both return 640. |

Regenerate any output with `python3 src/example.py <ID>`.
