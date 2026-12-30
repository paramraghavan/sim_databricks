=== idea
### What Silver promises
Bronze has everything, right or wrong. Silver makes a promise to its readers: **one row for each order, with the right types, and with the newest values.** Whoever reads it doesn't have to clean anything.

To get there, four things must happen:

| Problem in Bronze | What we do |
|---|---|
| Everything is text | Change it to the right type: `INT`, `DATE`, `DECIMAL` |
| `PAID`, ` Ben ` | Small letters, and no spaces around the text |
| Order 4 is there twice | Keep only the newest row for each order |
| The amount `abc` | Leave the row out, and list it for the people who sent it |

### Insert or update?
On the first day, every order is new. On the second day, some orders are new, and some are corrections of old ones. A simple `INSERT` would add the correction as a second row. What you need is: **if the order is there, update it. If not, insert it.** People call this an **upsert**. In SQL it is the command `MERGE`.

### What makes a row unique?
Before you write a `MERGE`, you need two answers:

- **The key:** which column says that two rows are about the same thing? Here it is `order_id`.
- **The order:** which column says which row is newer? Here it is `updated_at`.

If you can't answer both, ask the people who own the data. Don't guess.

### Late data
Files don't always arrive in the right order. An old correction can come after a newer one. So the `MERGE` only updates when the incoming row is really newer: `s.updated_at > t.updated_at`. Without this check, old values could replace new ones, and nobody would notice.

### Which way to change a table?

| What you have | Use |
|---|---|
| Only new rows, never corrected | `INSERT INTO` |
| The full list, and it is small | `INSERT OVERWRITE` |
| One complete day or month again | `INSERT INTO ... REPLACE WHERE` |
| New and changed rows, mixed | `MERGE INTO` |
| Changes, and the old values matter | `MERGE` or `AUTO CDC`, with history |
| A rule for rows that are there | `UPDATE` or `DELETE` |

Not sure? In a notebook or a job, take `MERGE` on the key.
=== steps
## Run the query
Do: Click **Open the query**, and then **Run**.
Happens: The table `orders_silver` is made, and the `MERGE` fills it. The next result shows 3 orders: 1, 2, and 4.
Where: **Catalog**, `workspace`, `shop_demo`, `orders_silver`.
Why: From 5 rows, one was a duplicate, and one had no usable amount. 5 - 1 - 1 = 3. Do this small sum every time. If it doesn't fit, a rule is wrong.
## Compare with Bronze
Do: Look at order 2 in the result. In Bronze it was ` Ben ` and `PAID`.
Happens: Now it is `Ben` and `paid`. The amount is a number with two decimals, and the date is a real date.
Why: Now `WHERE status = 'paid'` finds all paid orders, and `sum(amount)` works.
## Read the list of bad rows
Do: Look at the last result.
Happens: Order 3 with the amount `abc`, and the file that it came from.
Why: Send such a list to the people who own the data. They can repair the source. If you only drop the row, the sales are too low, and nobody knows why.
## Run it again
Do: Click **Run** once more.
Happens: Nothing changes. Silver still has 3 orders.
Why: No row in Bronze is newer than the row in Silver, so the `MERGE` has nothing to do.
=== code
## The inner SELECT: clean first
`trim(customer)` removes the spaces at both ends. `lower(trim(status))` makes `PAID` and `paid` the same. `CAST(order_date AS DATE)` changes text to a date. `try_cast(amount AS DECIMAL(10,2))` changes text to a number, and gives `NULL` when it can't.

A plain `CAST` stops the whole query at a bad value. That is good when a bad value should never happen, and bad when one wrong row must not stop the others.
## row_number() ... WHERE rn = 1
For each order, the rows are numbered from the newest to the oldest. `rn = 1` is the newest. This also removes the exact copy of order 4: one copy gets number 1, and the other gets number 2.
## WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE
The order is in Silver, and the new row is newer: replace the values. If it is older, or equally old, no rule fits, and nothing happens.
## WHEN NOT MATCHED THEN INSERT
The order isn't in Silver yet: add it. The list of columns says which value goes where. Write the names, and don't rely on the order of the columns.
=== try
## What if you forget to remove the duplicates?
```sql
CREATE OR REPLACE TABLE workspace.shop_demo.merge_test (order_id INT, status STRING);
INSERT INTO workspace.shop_demo.merge_test VALUES (4, 'open');

MERGE INTO workspace.shop_demo.merge_test AS t
USING (SELECT * FROM VALUES (4, 'paid'), (4, 'cancelled') AS v(order_id, status)) AS s
ON t.order_id = s.order_id
WHEN MATCHED THEN UPDATE SET status = s.status;
```
It fails with `DELTA_MULTIPLE_SOURCE_ROW_MATCHING_TARGET_ROW_IN_MERGE`. Two rows want to change the same order, and Delta doesn't guess which one is right. Remember this error. Its cure is `row_number()`. Remove the test table with `DROP TABLE workspace.shop_demo.merge_test`.
## Look at the number of changed rows
```sql
DESCRIBE HISTORY workspace.shop_demo.orders_silver;
```
Find the lines with `MERGE`, and look at `operationMetrics`. It says how many rows were inserted and updated.
=== questions
## What is an upsert?
Update the row if its key is there, and insert it if not. In SQL it is `MERGE`.
## Why do you compare updated_at in the MERGE?
So that an old correction that arrives late doesn't replace a newer value.
## Why is there try_cast and not CAST for the amount?
`CAST` would stop the whole load at `abc`. `try_cast` gives `NULL`, so the other rows get through, and the bad one can be listed.
## Bronze has 5 rows and Silver has 3. Is something wrong?
Not if you can explain the difference: one duplicate, and one bad amount.
