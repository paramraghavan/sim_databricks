=== idea
### How to practise
Reading a solution feels like understanding. Writing one shows whether it is true. So do it in this order for each task:

1. Say in words what the result should look like: which columns, and what one row means.
2. Work out the right answer by hand. The tables are so small that you can.
3. Write the query. Compare it with your number.
4. Look at the solution only when it works, or after ten minutes.

### The tables

| Table | One row is | Look out for |
|---|---|---|
| `customers` | one customer | Four people. Dee has no order |
| `orders` | one order | Order 105 belongs to customer 9, whom nobody knows. Order 103 is cancelled |
| `payments` | one payment | Order 101 was paid in two parts |

### Three ideas that you need

**A join can lose rows.** `JOIN` keeps only orders with a known customer. `LEFT JOIN` keeps all orders, and shows `NULL` where the customer is unknown. When money disappears from a report, this is often the reason.

**A join can repeat rows.** If an order has two payments, a join with `payments` shows the order twice, and its amount is added twice. So first make one row for each order, and then join.

**What isn't there can't be counted.** If nobody bought anything on March 2, there is no row for March 2. If the report should say 0, you must bring the days yourself, and join the orders to them.
=== steps
## Make the tables
Do: Click **Open the notebook**, and run the first code cell.
Happens: You get three small tables in `workspace.practice`.
Where: **Catalog**, `workspace`, `practice`. Your notebook is on the page **Workspace**.
Why: You can run this cell again at any time to begin anew.
## Tasks 1 and 2: joins
Do: Write your query under each task, and run it.
Happens: Task 1 must add up to 270 dollars. Task 2 has one name.
Why: Task 1 is about rows that a join loses. In task 2, you look for something that is **not** there. There is a join for exactly that: `LEFT ANTI JOIN`.
## Tasks 3 and 4: cleaning
Do: Clean the three amounts, and find the newest status.
Happens: Task 3 gives 80, 1200.50, and `NULL`. Task 4 gives `sent` for order 1, and `open` for order 2.
Why: These are the two parts of every Silver table: the right types, and the newest row for each key.
## Task 5: find the bug
Do: Run the query that says 370. Take away the `sum`, look at the single rows, and find the order that is there twice.
Happens: Order 101 has two payments, so its 100 dollars count twice. 270 + 100 = 370.
Why: When a sum is wrong, always look at the rows before they are added up.
## Tasks 6 and 7: missing days, and a load that can run twice
Do: Write both queries. Run the one for task 7 twice.
Happens: Task 6 has five rows, two of them with 0. After task 7 there are 6 orders, also after the second run.
Why: `sequence` and `explode` make the list of days. `MERGE` makes the load idempotent.
## Task 8: break it, and bring it back
Do: Run the cell without the `WHERE`. Find the version before the mistake in the history. Then use `RESTORE`.
Happens: All orders are cancelled, and then they are right again.
Why: Now you have done it once without fear. On the day when it really happens, you will be calm.
## Compare
Do: Open the notebook `exercises_solutions` in the Workspace.
Happens: You see one solution for each task. Yours may look different, and be right as well.
Why: Compare the results first, and the code afterwards.
=== code
## Hints for tasks 1 and 2
Task 1: begin with `orders`, not with `customers`. Use `LEFT JOIN`, and `coalesce(c.city, 'unknown')` for the customer whom nobody knows.

Task 2: `FROM customers LEFT ANTI JOIN orders ON ...` keeps the customers that have **no** match.
## Hints for tasks 3 and 4
Task 3: `trim` for the spaces, `replace` for the comma, and `try_cast` at the end.

Task 4: `row_number()` with `PARTITION BY order_id ORDER BY changed_at DESC`, and then `WHERE rn = 1`.
## Hints for tasks 5 and 6
Task 5: `sum(paid)` with `GROUP BY order_id` in a `WITH` part, and then join.

Task 6: `explode(sequence(DATE'2026-03-01', DATE'2026-03-05'))` makes the days. The condition `status = 'paid'` belongs into the `ON`, and not into the `WHERE`. In the `WHERE`, it would remove the empty days again.
## Hints for tasks 7 and 8
Task 7: `MERGE INTO`, with `VALUES` as the source.

Task 8: the version that you want is one lower than the version of the `UPDATE`.
=== try
## Task 6 with the mistake
```sql
SELECT d.day, coalesce(sum(o.amount), 0) AS sales
FROM (SELECT explode(sequence(DATE'2026-03-01', DATE'2026-03-05')) AS day) AS d
LEFT JOIN workspace.practice.orders AS o ON o.order_date = d.day
WHERE o.status = 'paid'
GROUP BY d.day ORDER BY d.day;
```
The empty days are gone. For them, `o.status` is `NULL`, and the `WHERE` removes the row. A condition on the right table in the `WHERE` turns a `LEFT JOIN` into a normal `JOIN`.
=== questions
## Your join returns fewer orders than the table has. Why?
Some orders have no match on the other side. Use `LEFT JOIN`, and look at the rows with `NULL`.
## Your join returns more orders than the table has. Why?
The other side has several rows for one key. Make one row for each key first.
## How do you check a join quickly?
Count the rows before and after it.
