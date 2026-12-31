=== idea
### The same idea, in Python
Lesson 12 described a pipeline in SQL. You can do the same in Python. Each table is a **function** that returns a DataFrame, and a line that begins with `@` above it says what kind of table it is. Such a line is called a **decorator**.

```
@dp.table
def order_events():
    return ...        the function's name becomes the table's name
```

You never call these functions yourself. The pipeline reads all of them, looks at which table reads which, and runs them in the right order.

### SQL or Python?
Take SQL when it is enough. It is shorter, and more people can read it. Take Python when you need something that SQL doesn't have: a loop that makes ten similar tables, a function that you want to test, or a Python library.

### What is new here: deletes
In lesson 12, a row could be new or changed. In this lesson the source sends **events** with an operation: `INSERT`, `UPDATE`, or `DELETE`. This is **change data capture** (CDC). Many tools that copy a database send their changes in this form. A delete arrives as a normal line in the file, with the key and nearly nothing else.

So the pipeline must know two things more:

- Which events mean "delete this row"?
- Which columns belong to the message, and not to the order? Here they are `op` and `seq`. They shouldn't be in the final table.

### Why a sequence number?
The events have `seq`, a number that only goes up. It is better than a time. Two changes in the same second have the same time, but never the same number.
=== steps
## Create the pipeline
Do: Click **Create the pipeline**.
Happens: You see one Python file. The button also made the catalog `shop`, if it wasn't there, and the volume `shop.bronze.landing`.
Where: The pipeline is on the page **Pipelines**. The volume is in **Catalog**, `shop`, `bronze`, `landing`.
Why: Read the function names first: `order_events`, `clean_events`, and `daily_revenue`. Together with `orders`, they are the plan of the pipeline.
## Put in the file, and run
Do: Come back to this page, and click **Put it there for me**. Open the pipeline again, and run it.
Happens: 6 events are read. One is dropped, because the amount `abc` isn't a number. `orders` has two rows: 101 with 120 dollars, and 103, which is cancelled.
Where: The tables are in **Catalog**, `shop`, `pipe`. `clean_events` isn't there, because it is only a temporary view.
Why: Order 102 was inserted by event 2 and deleted by event 6. The pipeline looks at all the events of an order, and keeps the result of the newest one.
## Look at Gold
Do: Open `daily_revenue` in the catalog.
Happens: 1 paid order, 120 dollars.
Why: It is the same result as in the lesson Bronze, Silver, and Gold by hand, with the same events. There you wrote the `MERGE` yourself.
=== code
## @dp.table and spark.readStream
A function with `spark.readStream` makes a **streaming table**: it reads each new file once. `format("cloudFiles")` is Auto Loader. A function with `@dp.materialized_view` and `spark.read` makes a table that always fits all rows.

`from pyspark import pipelines as dp` is the new name of the library. Older code says `import dlt`, and `@dlt.table`.
## @dp.expect_or_drop
```
@dp.expect_or_drop("good_amount", "op = 'DELETE' OR amount IS NOT NULL")
```
The name of the rule, and the condition. Rows that break it are dropped and counted. Look at the first part: a delete has no amount, and that is fine. Without it, the pipeline would drop the deletes, and order 102 would stay for ever. This mistake is easy to make, and hard to notice.
## @dp.temporary_view
A step in between that isn't saved as a table. Use it when nobody else needs the result.
## create_auto_cdc_flow
| Argument | Meaning |
|---|---|
| `keys` | What makes a row unique |
| `sequence_by` | What says which event is newer |
| `apply_as_deletes` | Which events remove the row |
| `except_column_list` | Columns that don't go into the table |
| `stored_as_scd_type` | `1` keeps the newest values, `"2"` keeps the old ones, too |
=== try
## Compare with the table that you made by hand
```sql
SELECT order_id, amount, status FROM shop.pipe.orders ORDER BY order_id;
```
If you did the lesson Bronze, Silver, and Gold by hand, compare it with `shop.silver.orders`. The orders 101 and 103 are the same.
## Break the rule for deletes
In the pipeline, change the rule `good_amount` to `amount IS NOT NULL`, and save. Don't run it yet. Say first what will be different in `orders`. The delete event of order 102 has no amount, so it would be dropped, and 102 would stay. To see it, you need an empty target, because the events were already read. Then change the rule back.
=== questions
## Who calls the function order_events?
The pipeline. You only define it. It decides when each function runs.
## Why does the rule allow deletes without an amount?
A delete event has only the key. If the rule dropped it, the order would never be deleted.
## How do you get a table that keeps old values?
Set `stored_as_scd_type="2"`. The lesson [Keep history with SCD1 or SCD2](#/learn/uc8) explains what you get.
