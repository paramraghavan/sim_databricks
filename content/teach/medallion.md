=== idea
### Three layers
Data arrives with mistakes. If you repair it while you load it, you lose the original. And if every report repairs it in its own way, the reports don't agree. So the work is split into three layers:

| Layer | Question that it answers | Who uses it |
|---|---|---|
| **Bronze** | What exactly did we receive? | Engineers, when something has to be checked or built again |
| **Silver** | What is true now? One clean row for each order | Analysts and data scientists |
| **Gold** | What does the business want to know? | Dashboards and reports |

This is called the **medallion architecture**. The layers are normal tables. Nothing in Databricks forces you to use them. It is a habit that saves you when things go wrong: if a rule in Silver was wrong, you correct the rule and build Silver again from Bronze. You don't have to ask the source to send the data again.

### Events, not rows
In this lesson the source doesn't send a table. It sends **events**: "order 101 was inserted", "order 101 was updated", "order 102 was deleted". Such a stream of changes is called **change data capture**, or CDC. Each event has a number, `seq`, that says which one is newer. Events can arrive late or twice, so the order of arrival isn't enough.

### Idempotent: a second run does no harm
A load is **idempotent** if you can run it twice and get the same result. This matters because jobs do run twice: after a failure, or because somebody clicked again. `INSERT` isn't idempotent, because it adds the rows again. `MERGE` with a check on `seq` is.

### Constraints
A **constraint** is a rule that the table itself checks, such as "the amount is never negative". A program can forget a check. The table can't.

### Star schema
Gold tables for reports often have this form: one **fact table** in the middle with what happened (orders, amounts), and **dimension tables** around it with who and where (customers, cities). Reports join the facts with the dimensions that they need.
=== steps
## Step 1: make the places
Do: Click **Open the notebook**. Run the first code cell with Shift+Enter.
Happens: You get a new catalog, `shop`, with the schemas `bronze`, `silver`, and `gold`. They are empty.
Where: **Catalog**, and then `shop`. It is a catalog of its own, next to `workspace`.
Why: With one schema for each layer you can give different people access to each one. Lesson 13 shows how to give such rights.
## Step 2: Bronze
Do: Run the next code cell.
Happens: Four orders arrive, and are saved as they came: with spaces around the name, with `PAID` and `paid`, and with the amount `abc`.
Where: **Catalog**, `shop`, `bronze`, `order_events`.
Why: All of the columns that could be wrong are text. A text column accepts everything. If `amount` were a number here, the load would stop at `abc`, or the bad value would be lost.
## Step 3: Silver
Do: Run the cell with `MERGE`, and then the one that shows the table. Then run the one that lists the bad amounts.
Happens: Silver has 3 rows: 101, 102, and 103. Names have no spaces, and the status is in small letters. The last query shows order 104 with `abc`.
Where: **Catalog**, `shop`, `silver`, `orders`.
Why: A row that can't be used must not disappear quietly. Somebody has to hear about it. So for every rule that drops rows, write a query that counts or lists them.
## Step 4: Gold
Do: Run the next cell.
Happens: One row: 2 paid orders, 180 dollars.
Where: **Catalog**, `shop`, `gold`, `daily_revenue`.
Why: A dashboard reads one small table with the finished number. It doesn't need to know what `paid` means, or how to clean an amount.
## A change arrives
Do: Run the cell that adds two events. Then run the Silver cell and the Gold cell again. The code is the same as before.
Happens: Order 101 now costs 120, and order 102 is gone. Gold says 1 paid order, 120 dollars.
Why: Bronze now has 6 events, because it only adds. Silver takes the newest event for each order. You didn't write special code for "the next day". Good load code is the same on every day.
## Look back
Do: Run the cell with `DESCRIBE HISTORY`.
Happens: You see Silver before and after the change.
Why: Each `MERGE` made one new version of the table.
## A star schema
Do: Run the next cell.
Happens: A table for the customers, a table for the orders, and a report by city.
Where: **Catalog**, `shop`, `gold`. The new tables are `dim_customer` and `fact_orders`.
Why: If a customer moves, you change one row in `dim_customer`, and not a thousand orders.
## Break a rule on purpose
Do: Run the last cell. It fails, and it should.
Happens: You see `DELTA_VIOLATE_CONSTRAINT_WITH_VALUES`. The amount -40 breaks the rule. The good row, 201, wasn't added either.
Why: That is the A in ACID. The `INSERT` is one change, so it happens completely or not at all. With half of it inside, you wouldn't know which rows to send again.
=== code
## MERGE INTO ... USING ... ON
`MERGE` compares two tables. `t` is the target, here Silver. `s` is the source: the cleaned rows from Bronze. `ON t.order_id = s.order_id` says which rows belong together. Then you say what happens:

| Case | What we do |
|---|---|
| Matched, newer, and the event is a delete | `DELETE` |
| Matched, and newer | `UPDATE` |
| Not matched, and not a delete | `INSERT` |
| Everything else | Nothing |

The order matters: the first case that fits is used.
## row_number() OVER (PARTITION BY order_id ORDER BY seq DESC)
A **window function**. It gives each row a number inside its group, and doesn't join the rows together. Here: for each order, number the events from the newest to the oldest. Then `WHERE rn = 1` keeps only the newest.

`MERGE` needs this. If two source rows match the same target row, Delta can't know which one to take, and stops with an error.
## try_cast(amount AS DECIMAL(10,2))
`CAST` stops the query when a value doesn't fit. `try_cast` gives `NULL` instead, so one bad row doesn't stop a million good ones. You can then look for the `NULL`s.

`DECIMAL(10,2)` has exactly two decimals. Use it for money. `DOUBLE` stores numbers like 0.1 only nearly, and long sums become wrong by some cents.
## ADD CONSTRAINT ... CHECK
The rule is tested on every later write. When you add it, Delta also tests the rows that are already there. If one of them breaks the rule, the rule isn't added.
=== try
## Is the load idempotent?
```sql
SELECT count(*) AS bronze_events FROM shop.bronze.order_events;
SELECT count(*) AS silver_orders FROM shop.silver.orders;
```
Note both numbers. Run the cell with the Silver `MERGE` once more, and count again. Both numbers stay the same. Now think: what if you ran the cell with `INSERT INTO shop.bronze.order_events` again? Bronze would get the same events twice, and Silver would still be right. That is why Silver has the check on `seq`.
## Which rules does the table have?
```sql
SHOW TBLPROPERTIES shop.silver.orders;
```
Look for `delta.constraints.amount_not_negative`. The rule is part of the table, so every tool that writes to it must follow it.
=== questions
## Why don't you clean the data while you load it into Bronze?
Because you would lose the original. If a cleaning rule turns out to be wrong, you can build Silver again only if Bronze has everything that arrived.
## Which layer do dashboards read?
Gold. Sometimes Silver, for details. Not Bronze.
## An older event arrives after a newer one. What happens?
Nothing in Silver. `s.seq > t.seq` is false, so the older event doesn't replace the newer value. It is still kept in Bronze.
## Does a PRIMARY KEY stop duplicates in Databricks?
No. There it is only information for people and tools. `NOT NULL` and `CHECK` are really tested. You keep duplicates out with `row_number()` and `MERGE`.
