=== idea
### Say what, not how
In lessons 2 to 5 you wrote **how** to do everything: load this, then merge that, then rebuild. You also had to put the steps in the right order, and remember what was already done.

With a **declarative pipeline** you only write **what each table is**: "`pipe_orders_checked` is `pipe_orders_raw`, cleaned". Databricks reads all of these definitions, finds the order by itself, loads only what is new, and draws the picture. The product is called Lakeflow Spark Declarative Pipelines. Its older name is Delta Live Tables, or DLT.

| You did it yourself | The pipeline does it |
|---|---|
| Remember which files are loaded | Yes, each streaming table has its own memory |
| Run the steps in the right order | Yes, it looks at which table reads which |
| Write a `MERGE` with `row_number()` | Yes, with `AUTO CDC` |
| Count the rows that were dropped | Yes, with expectations |

### Two kinds of tables

| Kind | How it works | Use it for |
|---|---|---|
| **Streaming table** | Reads each new row **once**, and adds it | Bronze, and cleaning row by row |
| **Materialized view** | Always shows the result of its query on **all** rows | Gold: sums and counts |

Why can't a sum be a streaming table that reads each row once? Because order 1 can change from 100 to 120. The sum has to take back the old value. A materialized view does that, because its result always fits the whole table.

### Expectations
An **expectation** is a rule for each row, with a decision:

| You write | A bad row is |
|---|---|
| `EXPECT (...)` | kept, and counted |
| `EXPECT (...) ON VIOLATION DROP ROW` | left out, and counted |
| `EXPECT (...) ON VIOLATION FAIL UPDATE` | a reason to stop |

### AUTO CDC
`AUTO CDC` keeps one row for each key, with the newest values. You name the key and the column that says what is newer. It does the work of `row_number()` and `MERGE`, and it also gets late rows right.

### Three kinds of flows
A **flow** is the step that fills a table.

| Flow | What it does | Use it for |
|---|---|---|
| **Append** | Adds the new rows | Files and events |
| **AUTO CDC** | Applies inserts, updates, and deletes in the right order | Changes from a database |
| **Materialized view** | Refreshes the result of a query | Daily totals |

If the source sends no changes, but a full list every night, `AUTO CDC FROM SNAPSHOT` compares each list with the one before.

Careful with a **full refresh**: it empties a streaming table, and reads the source again. If the old files are gone, their rows are gone, too.
=== steps
## Create the pipeline
Do: Click **Create the pipeline**.
Happens: You see one file with four definitions. The button also made the volume `daily_orders`. It is empty.
Where: The pipeline is on the page **Pipelines**. The volume is in **Catalog**, `workspace`, `shop_demo`, `daily_orders`.
Why: This lesson has its own volume and its own tables, whose names start with `pipe_`. So it doesn't touch the tables of lessons 2 to 5.
## Day 1
Do: Come back to this page. At the first file, click **Put it there for me**. Open the pipeline again, and run it.
Happens: The picture shows four tables with arrows. 5 rows arrive in `pipe_orders_raw`. One row is dropped by `usable_row`: order 3, with the amount `abc`. `pipe_orders` has 3 orders.
Where: The four tables are in **Catalog**, `workspace`, `shop_demo`. Their names begin with `pipe_`.
Why: You never said in which order to build the tables. The pipeline saw that `pipe_orders_checked` reads from `pipe_orders_raw`.
## Day 2
Do: Put in the second file, and run the pipeline again.
Happens: Only 2 rows are read. Order 1 is updated to 120, and order 5 is inserted. The sum for March 1 changes, too.
Why: The streaming tables remember what they have read. Compare it with lesson 5: the same result, and you wrote no `MERGE`.
## Day 3
Do: Put in the third file, and run it once more.
Happens: The file has 3 rows. The row for order 1 is **older** than what you have, so it is ignored. Order 2 is cancelled. Order 6 is new.
Why: This is the late row from lesson 3. `SEQUENCE BY updated_at` says which row is newer, so the order of arrival doesn't matter.
=== code
## CREATE OR REFRESH STREAMING TABLE ... FROM STREAM read_files(...)
The word `STREAM` means: read each new row once. Together with `read_files` this is Auto Loader, in SQL. The first run reads all of the files. Later runs read only the new ones. "Streaming" doesn't mean that it runs all day. It means that it remembers.
## CONSTRAINT usable_row EXPECT (...) ON VIOLATION DROP ROW
The rule has a name, and the pipeline shows for each run how many rows broke it. `try_cast` makes `NULL` from a bad value, and the rule then finds the `NULL`.
## CREATE FLOW ... AS AUTO CDC INTO pipe_orders
```
KEYS (order_id)            -- which order is it?
SEQUENCE BY updated_at     -- which row is newer?
STORED AS SCD TYPE 1;      -- keep only the newest values
```
These are the same two questions as in lesson 3: the key, and the order. `SCD TYPE 2` would keep the old values, too. Lesson 8 explains the difference.
## CREATE OR REFRESH MATERIALIZED VIEW pipe_daily_sales
The query is the one from lesson 4. You don't say when to rebuild it. The pipeline brings it up to date on each run.
=== try
## Run it without a new file
Run the pipeline again, without a new file. The streaming tables read 0 rows, and nothing changes.
## Look at the late row
```sql
SELECT order_id, amount, updated_at, source_file
FROM workspace.shop_demo.pipe_orders_raw WHERE order_id = '1' ORDER BY updated_at;

SELECT * FROM workspace.shop_demo.pipe_orders ORDER BY order_id;
```
Bronze has three rows for order 1: 100, 110, and 120 dollars. Silver has 120, because that row has the newest time, although the row with 110 arrived last.
=== questions
## Streaming table or materialized view?
A streaming table reads each row once, and adds it. A materialized view always shows the result for all rows. So loads are streaming tables, and sums are materialized views.
## How does the pipeline know the order of the tables?
It reads the definitions. A table that is used by another one must be built first.
## Pipeline or job?
A pipeline says what the tables are. A job says when something runs, and what comes after what. A job can have a pipeline as one of its tasks.
## You run a pipeline and don't put in a file. What does it load?
Nothing. It remembers what it has read.
