=== idea
### Most days, nobody builds something new
Most of the work with data is looking after tables that are already there: checking them, repairing a row, removing duplicates, loading some days again. This notebook has a script for each of these. Read it once with the examples, and then copy the parts that you need.

### A safe way to change data
Every script that changes something follows the same four steps:

1. **Look.** Run a `SELECT` with the same `WHERE`. Are these really the rows?
2. **Note the version.** `DESCRIBE HISTORY ... LIMIT 1`. This number is your way back.
3. **Change.**
4. **Check.** Count again. If it is wrong, go back with `RESTORE`.

It takes one minute more. It saves the evening on which you forgot a `WHERE`.

### Window functions
Several of these scripts use a **window function**. `GROUP BY` joins many rows into one. A window function keeps every row, and lets each row look at its neighbours:

| Function | Question that it answers |
|---|---|
| `row_number()` | Which place does this row have in its group? |
| `sum(...) OVER` | How much is it up to this row? |
| `lag(...)` | What was the value in the row before? |

`PARTITION BY` says which rows belong together, and `ORDER BY` says in which order.

### Copies for tests
Never try something new on the real table. A **shallow clone** is a copy that takes seconds, because it only copies the log, and uses the same data files. When you change the copy, new files are written for the copy only. A **deep clone** copies the files, too. It takes longer, and doesn't depend on the original.
=== steps
## Make the table, and check it
Do: Click **Open the notebook**. Run the first two code cells.
Happens: The table `sales` has 6 rows. The check says `LOOK` for one line: a key is there twice.
Where: **Catalog**, `workspace`, `scripts_lab`, `sales`.
Why: Five checks in one query. Run something like it on every table that you didn't make yourself.
## Remove the duplicates
Do: Run the cell under **Remove duplicates**.
Happens: Order 2 is there twice, with 80 and with 85. Afterwards there are 5 rows, and order 2 has 85, the newer amount.
Why: "Which one do I keep?" is a decision. Here it is the row that was loaded last. `SELECT DISTINCT` wouldn't help, because the two rows aren't equal.
## Correct a row, and undo it
Do: Run the cells under **Correct a row** and **Undo**.
Happens: Order 3 changes from `open` to `paid`, and then back.
Why: The number 1 in `RESTORE` is right if you ran the notebook for the first time. On your own table, take the number from step 2.
## Running total, JSON, and shortcuts
Do: Run the next three cells one by one, and read each result.
Happens: You see how much each customer has bought up to each day. Then a text in JSON becomes two rows. Then six short ways of writing long queries.
Why: You don't have to remember them. It is enough to know that they exist.
## Build some days again
Do: Run the cell under **Build old days again**.
Happens: `sales_per_day` has three days: March 1, 2, and 4. March 5 isn't in the range.
Why: When data for last week was wrong, you want to load last week again, and not three years. `REPLACE WHERE` removes these days and adds the new ones, in one step.
## Change the columns, and make a test copy
Do: Run the remaining cells.
Happens: A column is added, filled, renamed, and removed. Then a clone is changed, and the original isn't. The last cell shows the size of each table.
Where: **Catalog**, `workspace`, `scripts_lab`, `sales_test`.
Why: These are the changes that people are most afraid of. Try them here, where nothing can break.
=== code
## The check with UNION ALL
Each `SELECT` gives one line: the name of a check, and the number of problems. `count_if(...)` counts the rows for which the condition is true. To add a check, add one more `SELECT`.
## INSERT OVERWRITE ... SELECT * EXCEPT (rn)
Replaces the table by its own cleaned content. `* EXCEPT (rn)` means: all columns, except the helper column with the row number.
## ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
"From the first row of this customer, up to this row." This makes a running total. Without this line, two orders on the same day would get the same total.
## from_json and explode
`from_json` turns a text into a structure with fields. You tell it the types. `explode` makes one row for each element of a list. After that it is a normal table. `o.customer.city` walks into the structure with points.
## REPLACE WHERE
The condition says which rows are removed. The `SELECT` must bring only rows that fit the condition. If it brings others, Delta refuses all of it. So write the same condition in both places.
=== try
## The missing WHERE
```sql
DESCRIBE HISTORY workspace.scripts_lab.sales_test LIMIT 1;
UPDATE workspace.scripts_lab.sales_test SET amount = 0;
SELECT sum(amount) FROM workspace.scripts_lab.sales_test;
```
This is the accident, on the test copy. Now repair it with `RESTORE TABLE workspace.scripts_lab.sales_test TO VERSION AS OF` and the number that you noted.
## The two largest orders of each customer
```sql
SELECT * FROM (
  SELECT customer, order_id, amount,
         row_number() OVER (PARTITION BY customer ORDER BY amount DESC) AS place
  FROM workspace.scripts_lab.sales
)
WHERE place <= 2;
```
"The top N of each group" is a question that you will hear often. Now you have the pattern.
=== questions
## What do you do before an UPDATE?
A `SELECT` with the same `WHERE`, and note the newest version number.
## GROUP BY or a window function?
`GROUP BY` if you want one row for each group. A window function if you want to keep every row, and add something about its group.
## What is the difference between a shallow and a deep clone?
A shallow clone uses the files of the original. It is fast, and good for short tests. A deep clone has its own files.
## How do you load only March 1 to 4 again?
`INSERT INTO ... REPLACE WHERE`, with the same range in the condition and in the query.
