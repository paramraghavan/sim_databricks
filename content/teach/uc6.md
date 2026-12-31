=== known
| You know | In Databricks |
|---|---|
| You write each step, and put them in the right order | You write only what each table **is**. The pipeline finds the order |
| `spark.readStream` with a checkpoint that you look after | A **streaming table**. It remembers what it has read |
| A view that is calculated each time | A **materialized view**: the result is stored, and kept up to date |
=== idea
### The same project, a second way
![By hand, you write every step and its order. In a pipeline, you write four tables, and the pipeline works out the rest](/static/img/l-uc6.svg)

You did it by hand first, so that you now see what the pipeline does for you. There are two kinds of tables:

- A **streaming table** reads each new row once, and adds it. Use it to load and to clean.
- A **materialized view** always fits all rows of its source. Use it for sums and counts.

The product is called Lakeflow Spark Declarative Pipelines. Older texts say **Delta Live Tables**, or DLT.
=== steps
## Create the pipeline
Do: Click **Create the pipeline**.
Happens: You see one file with four definitions. The button also made the volume `daily_orders`. It is empty.
Where: The pipeline is on the page **Pipelines**. The volume is in **Catalog**, `workspace`, `shop_demo`, `daily_orders`.
Why: This lesson has its own volume and its own tables, whose names start with `pipe_`. So it doesn't touch the tables of lessons 5 to 11.
## Day 1
Do: Come back to this page. At the first file, click **Put it there for me**. Open the pipeline again, and run it.
Happens: The picture shows four tables with arrows. 5 rows arrive in `pipe_orders_raw`. One row is dropped by `usable_row`: order 3, with the amount `abc`. `pipe_orders` has 3 orders.
Where: The four tables are in **Catalog**, `workspace`, `shop_demo`. Their names begin with `pipe_`.
Why: You never said in which order to build the tables. The pipeline saw that `pipe_orders_checked` reads from `pipe_orders_raw`.
## Day 2
Do: Put in the second file, and run the pipeline again.
Happens: Only 2 rows are read. Order 1 is updated to 120, and order 5 is inserted. The sum for March 1 changes, too.
Why: The streaming tables remember what they have read. Compare it with lesson 11: the same result, and you wrote no `MERGE`.
## Day 3
Do: Put in the third file, and run it once more.
Happens: The file has 3 rows. The row for order 1 is **older** than what you have, so it is ignored. Order 2 is cancelled. Order 6 is new.
Why: This is the late row from lesson 6. `SEQUENCE BY updated_at` says which row is newer, so the order of arrival doesn't matter.
=== more
## Pipeline or notebooks?
For new tables that are loaded, cleaned, and added up, many teams begin with a pipeline. Take notebooks when the work isn't a table, such as a call to another system, or when you need full control over each step. You can mix them: a job can have a pipeline as one task, and a notebook as the next one.
## Expectations
An **expectation** is a rule for each row, with a decision:

| You write | A bad row is |
|---|---|
| `EXPECT (...)` | kept, and counted |
| `EXPECT (...) ON VIOLATION DROP ROW` | left out, and counted |
| `EXPECT (...) ON VIOLATION FAIL UPDATE` | a reason to stop |
## AUTO CDC
`AUTO CDC` keeps one row for each key, with the newest values. You name the key and the column that says what is newer. It does the work of `row_number()` and `MERGE`, and it also gets late rows right.
## Three kinds of flows
A **flow** is the step that fills a table.

| Flow | What it does | Use it for |
|---|---|---|
| **Append** | Adds the new rows | Files and events |
| **AUTO CDC** | Applies inserts, updates, and deletes in the right order | Changes from a database |
| **Materialized view** | Refreshes the result of a query | Daily totals |

If the source sends no changes, but a full list every night, `AUTO CDC FROM SNAPSHOT` compares each list with the one before.

Careful with a **full refresh**: it empties a streaming table, and reads the source again. If the old files are gone, their rows are gone, too.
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
These are the same two questions as in lesson 6: the key, and the order. `SCD TYPE 2` would keep the old values, too. [Lesson 8](#/learn/uc8) explains the difference.

## CREATE OR REFRESH MATERIALIZED VIEW pipe_daily_sales
The query is the one from lesson 10. You don't say when to rebuild it. The pipeline brings it up to date on each run.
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
