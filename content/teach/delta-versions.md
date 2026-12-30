=== idea
### The problem with plain files
You can save a table as Parquet or CSV files. But what happens if a job stops in the middle of writing? Half of the new files are there, and readers see half a result. And after a wrong `UPDATE`, the old values are gone.

### What Delta Lake adds
A **Delta table** is a folder with two things in it:

```
prices/
  part-0001.parquet          the data
  part-0002.parquet
  _delta_log/                the diary of the table
    00000000000000000000.json   version 0
    00000000000000000001.json   version 1
```

The Parquet files hold the rows. The folder `_delta_log` is a **transaction log**. Each change adds one numbered entry: "these files now belong to the table, and these don't any more". Readers look at the log first. So a file that isn't in the log doesn't exist for them.

### What an UPDATE really does
Delta never edits a Parquet file. It writes a **new** file with the changed rows, and then writes a log entry that swaps the old file for the new one. The old file stays on the disk for a while. That gives you two things for free:

- **All or nothing.** The change counts only when the log entry is written. If the job stops before that, nothing has changed.
- **Time travel.** An older log entry still points to the older files, so you can read the table as it was.

### ACID in one minute

| Letter | Word | What it means for you |
|---|---|---|
| A | Atomicity | A change happens completely, or not at all |
| C | Consistency | Rows that break a rule of the table are refused |
| I | Isolation | You never see somebody else's half-finished change |
| D | Durability | What is written stays written |

### Lakehouse
A **data lake** is cheap storage with files. A **data warehouse** has reliable tables. A **lakehouse** is both: files in cheap storage, with a log that makes them behave like tables. On Databricks, every normal table is a Delta table, so you don't have to ask for it.
=== steps
## Run the query
Do: Click **Open the query**, and then **Run**. It has several statements, separated by `;`. They run one after another.
Happens: A schema and a table are made, with the price 100. Then the price changes to 120. The first result shows **120**, and the second shows **100**.
Where: **Catalog**, `workspace`, `shop_demo`, `prices`. The files are in `data/warehouse/workspace__shop_demo.db/prices` in the folder of the lab.
Why: The second query reads version 0. That version points to the old file, and the file is still there.
## Read the history
Do: Look at the last result, from `DESCRIBE HISTORY`.
Happens: You see one line for each version: version 0 with `CREATE OR REPLACE TABLE AS SELECT`, and version 1 with `UPDATE`. Each line has the time, and what was done.
Why: This is the first place to look when a number changed and nobody knows why. If you run the query again, new versions are added, and the numbers continue. The table keeps its history even with `CREATE OR REPLACE`.
## Find it in the catalog
Do: Click **Catalog**, open `workspace`, then `shop_demo`, then `prices`. Look at the tab **History**.
Happens: The same list, without writing any SQL.
Why: In a real workspace you often look at tables that somebody else made. The catalog shows their columns, some rows, their history, and where the data came from.
=== code
## CREATE SCHEMA IF NOT EXISTS
Makes the box `shop_demo` in the catalog `workspace`. With `IF NOT EXISTS`, a second run doesn't fail. Use it in every script that may run twice.
## CREATE OR REPLACE TABLE ... AS SELECT
Makes a table from the result of a query. People say **CTAS**, for "create table as select". The columns and their types come from the query. If the table is already there, its content is replaced, in one step.
## UPDATE ... WHERE order_id = 101
Changes the rows that match. Without the `WHERE`, **every** row changes. That is one of the most common accidents, and the next version of the table keeps it. Look at the rows with a `SELECT` and the same `WHERE` first.
## VERSION AS OF 0
Reads an older version, and changes nothing. You can use a time, too: `TIMESTAMP AS OF '2026-03-01 08:00:00'`.
=== try
## Bring the old version back
```sql
RESTORE TABLE workspace.shop_demo.prices TO VERSION AS OF 0;
SELECT * FROM workspace.shop_demo.prices;
DESCRIBE HISTORY workspace.shop_demo.prices;
```
The price is 100 again. Look at the history: `RESTORE` didn't delete anything. It added a new version that is the same as version 0. So you can undo an undo, too: `RESTORE` to version 1 brings the new price back. Do that before you click **Check my work** again.
## Compare two versions
```sql
SELECT now.order_id, before.amount AS amount_before, now.amount AS amount_after
FROM workspace.shop_demo.prices VERSION AS OF 1 AS now
JOIN workspace.shop_demo.prices VERSION AS OF 0 AS before USING (order_id);
```
A version is just a table that you can read. So you can join two of them, and see what changed.
=== questions
## Is time travel a backup?
No. A cleanup command, `VACUUM`, removes old files. By default it keeps 7 days. After that, the old versions can't be read any more.
## What are the two parts of a Delta table?
Parquet files with the rows, and the folder `_delta_log`, which says which files belong to which version.
## A job stops while it writes 10 files. What do readers see?
The table as it was before. The new files aren't in the log yet, so they don't count.
## May I delete an old Parquet file by hand?
Never. The log still names it, and then the table can't be read. Use `DELETE` for rows, and `VACUUM` for old files.
