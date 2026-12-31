=== idea
### From files to tables
In the lesson about files you wrote Parquet files. Parquet is good for reading, but it can't update a row, and it can't undo anything. `saveAsTable` makes a **Delta table** instead: the same Parquet files, plus the log. Then you have a name instead of a path, and `UPDATE`, `MERGE`, history, and permissions.

If you haven't done [Undo a mistake with Delta](#/learn/delta-versions) yet, read its first part. It explains the log.

### Two ways to write
You can use SQL inside Python, with `spark.sql(...)`, or the class `DeltaTable`. Both do the same. SQL is easier to read. The class is better when conditions and columns are put together by code.

### Replace a part of a table
Often you load a whole month again, because the source has corrected it. You have three choices:

| Choice | Problem |
|---|---|
| Overwrite the table | The other months are gone |
| Delete the month, and then append | If the job stops in between, the month is missing |
| `replaceWhere` | None. It removes and adds in one transaction |

### When a column is new
Delta refuses data that doesn't fit the table. This is called **schema enforcement**, and it protects you from mistakes. If the new column is welcome, you say so with `mergeSchema`. This is called **schema evolution**. The old rows then show `NULL` in the new column.

### The change data feed
The history says **that** something was updated. The **change data feed** says **which rows**, and shows them before and after the change. With it, the next table can take only the rows that changed, and doesn't have to read everything. You switch it on for each table, and it notes only the changes from that moment on.
=== steps
## Make the table
Do: Click **Open the notebook**. Run the cells up to the one that prints the name of the table.
Happens: You get a table with a random ending, such as `guide_orders_1a2b3c4d`.
Where: **Catalog**, `workspace`, `pyspark_lab`. The cell prints the full name of the table.
Why: `errorifexists` stops if a table with this name is there. So you never replace something by mistake. The random name lets you run the lesson again.
## MERGE
Do: Run the next cell.
Happens: Order 101 now costs 135, and order 108 is new.
Why: `source_seq` is the guard: only a row with a higher number may change the table.
## The same again, with DeltaTable
Do: Run the next cell.
Happens: Nothing changes.
Why: The changes are the same as before, and the guard refuses them. The load is idempotent.
## Replace April
Do: Run the next cell.
Happens: March and April are both there. Only the rows of April were written again.
Why: The `assert` in front is important. If the new April is empty, `replaceWhere` would remove April, and add nothing.
## Travel in time
Do: Run the next cell.
Happens: The history, and then order 101 twice: 120 in version 0, and 135 now.
Why: Look at `operationMetrics`. It says how many rows each change touched. If you expected 2 and see 200000, stop.
## Add a column
Do: Run the next cell.
Happens: Order 109 has the channel `web`, and the older order 101 has `NULL`.
Why: Without `mergeSchema`, this write fails. Try it below.
## Read the changes
Do: Run the last cell.
Happens: Two rows for order 101: `update_preimage` with the old amount, and `update_postimage` with the new one.
Why: A later step can now update its totals from these two rows only.
=== code
## whenMatchedUpdateAll(condition=...)
Update all columns, if the condition is true. It is the same as `WHEN MATCHED AND ... THEN UPDATE SET *`. Nothing happens before `.execute()`. If you forget it, there is no error, and no change.
## .option("replaceWhere", april)
A condition as text. All rows of the new data must fit it. If one row belongs to May, Delta stops the write.
## .option("versionAsOf", 0)
Reads the table as it was in version 0. There is also `timestampAsOf` with a time.
## TBLPROPERTIES (delta.enableChangeDataFeed = true)
A setting that is saved with the table. It is valid for every program that writes to it.
=== try
## Forget mergeSchema
Add a cell at the end of the notebook:
```python
from pyspark.sql.functions import lit
(orders.where("order_id = 105").withColumn("order_id", lit(110)).withColumn("coupon", lit("X"))
 .write.format("delta").mode("append").saveAsTable(delta_table))
```
It fails, because the table has no column `coupon`. The error also names the option that would allow it. Before you use the option, ask whether the column is really wanted, or only a spelling mistake.
## How many files does the table have?
```python
spark.sql(f"OPTIMIZE {delta_table}")
spark.sql(f"DESCRIBE HISTORY {delta_table}").select("version", "operation").show(20, False)
```
Each small write made at least one small file. `OPTIMIZE` puts them together. The rows are the same, and the history has one more line.
=== questions
## What does saveAsTable give you that write.parquet doesn't?
A name in the catalog, updates, history, undo, and permissions.
## Why is replaceWhere better than delete and append?
It is one transaction. If it fails, the old month is still there.
## What is the difference between the history and the change data feed?
The history has one line for each change. The feed has the rows, before and after.
