=== known
| You know | In Databricks |
|---|---|
| Overwrite a Parquet table, and the old rows are gone | Every change makes a new **version**. The old one can still be read |
| Restore a backup, or run the load again | `RESTORE TABLE ... TO VERSION AS OF` |
=== idea
### Every change makes a new version
![Three versions of a table. Version 0 has the price 100. A wrong update makes version 1 with 120. RESTORE makes version 2, with 100 again](/static/img/l-delta-versions.svg)

A Delta table is a folder with your Parquet files and a log. The log says which files belong to which version. So you have an undo, and if a job stops halfway, readers still see the old version.

In Databricks, every normal table is a Delta table. `orders_silver`, which you made in lesson 6, is one, too.
=== steps
## Change a price, and undo it
Do: Click **Open the query**, and then **Run**. It has several statements, and they run one after another.
Happens: The price is 100, and then it changes to **120**. `VERSION AS OF 0` still says **100**. Then `RESTORE` brings version 0 back, and the last price is **100** again.
Where: **Catalog**, `workspace`, `shop_demo`, `prices`.
Why: Somebody forgets a `WHERE`, and all prices are wrong. It happens to everybody once. Now you know the way back.
## Read the history
Do: Look at the last result, from `DESCRIBE HISTORY`.
Happens: One line for each version: the table was made, then `UPDATE`, and then `RESTORE`.
Why: This is the first place to look when a number changed and nobody knows why. `RESTORE` deleted nothing. It added a version, so you can undo the undo, too.
## Find it in the catalog
Do: Click **Catalog**, open `workspace`, then `shop_demo`, then `prices`. Look at the tab **History**.
Happens: The same list, without writing any SQL.
Why: In a real workspace you often look at tables that somebody else made. The catalog shows their columns, some rows, their history, and where the data came from.
=== more
## ACID in one minute
| Letter | Word | What it means for you |
|---|---|---|
| A | Atomicity | A change happens completely, or not at all |
| C | Consistency | Rows that break a rule of the table are refused |
| I | Isolation | You never see somebody else's half-finished change |
| D | Durability | What is written stays written |
## Lakehouse
A **data lake** is cheap storage with files. A **data warehouse** has reliable tables. A **lakehouse** is both: files in cheap storage, with a log that makes them behave like tables. On Databricks, every normal table is a Delta table, so you don't have to ask for it.
=== code
## UPDATE ... WHERE order_id = 101
Changes the rows that match. Without the `WHERE`, **every** row changes. That is one of the most common accidents, and the next version of the table keeps it. Look at the rows with a `SELECT` and the same `WHERE` first.
## VERSION AS OF 0
Reads an older version, and changes nothing. You can use a time, too: `TIMESTAMP AS OF '2026-03-01 08:00:00'`.
## RESTORE TABLE ... TO VERSION AS OF 0
Makes the table as it was in version 0. First find the right number with `DESCRIBE HISTORY`: it is the version **before** the mistake.
=== try
## Compare two versions
```sql
SELECT now.order_id, before.amount AS amount_before, now.amount AS amount_after
FROM workspace.shop_demo.prices VERSION AS OF 1 AS now
JOIN workspace.shop_demo.prices VERSION AS OF 0 AS before USING (order_id);
```
A version is just a table that you can read. So you can join two of them, and see what changed.
## Look at the history of your Silver table
```sql
DESCRIBE HISTORY workspace.shop_demo.orders_silver;
```
Each run of the `MERGE` that changed something is a version. The column `operationMetrics` says how many rows were added and updated.
=== questions
## Is time travel a backup?
No. A cleanup command, `VACUUM`, removes old files. By default it keeps 7 days. After that, the old versions can't be read any more.
## What are the two parts of a Delta table?
Parquet files with the rows, and the folder `_delta_log`, which says which files belong to which version.
## A job stops while it writes 10 files. What do readers see?
The table as it was before. The new files aren't in the log yet, so they don't count.
## May I delete an old Parquet file by hand?
Never. The log still names it, and then the table can't be read. Use `DELETE` for rows, and `VACUUM` for old files.
