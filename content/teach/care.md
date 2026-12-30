=== idea
### Why a table becomes slow
A job that runs every five minutes writes at least one small file each time. After a month, that is more than 8000 files. To read the table, Spark must open each one. Opening a file takes time, even if there are only ten rows in it. This is called the **small files problem**.

### Three kinds of housekeeping

| Command | What it does | What it doesn't do |
|---|---|---|
| `OPTIMIZE` | Puts small files together into larger ones | It doesn't change the rows |
| `CLUSTER BY` | Keeps similar rows in the same files | It isn't an index |
| `VACUUM` | Deletes files that no recent version needs | It doesn't make queries faster. It saves storage |

### Data skipping
For each file, Delta notes the smallest and the largest value of the columns. When you ask for March 5, Spark looks at these notes first. A file with the days March 1 to March 3 can't have a March 5, so Spark doesn't open it. This is called **data skipping**.

It works only if similar rows are together. If every file has some rows of every day, no file can be skipped. `CLUSTER BY (order_date)` keeps the rows of a day together. Databricks calls this **liquid clustering**, and recommends it for new tables instead of partitions.

Which column? The one that is most often in your `WHERE`.

### VACUUM and time travel
An `UPDATE` or `OPTIMIZE` leaves the old files in the folder, so that you can read old versions. `VACUUM` deletes those that are older than a limit, by default 7 days. After that, the versions that need them can't be read any more. So `VACUUM` is the moment when "deleted" becomes really deleted.

### Do I have to do this by hand?
On Databricks, usually not. For managed tables in Unity Catalog, **predictive optimization** runs these commands for you. You should still know what they do, because you will meet them in every history, and because external tables don't get this service.
=== steps
## Make a table with three small files
Do: Click **Open the query**, and then **Run**. All of the statements run one after another.
Happens: A table is made. Three `INSERT`s write one row each.
Where: **Catalog**, `workspace`, `care_lab`, `orders`. Its files are in `data/warehouse/workspace__care_lab.db/orders`.
Why: This is the small files problem in a very small form.
## Count the files before and after
Do: Find the two results of `DESCRIBE DETAIL`. Scroll to the right, to the column `numFiles`.
Happens: First 3, and after `OPTIMIZE` 1.
Why: The three rows are the same. Only the way they are stored has changed.
## Look for old files
Do: Look at the last result, from `VACUUM ... DRY RUN`.
Happens: The list is empty.
Why: The three old files are still in the folder, but they are only some seconds old. `VACUUM` leaves files alone that are younger than 7 days. `DRY RUN` only shows what it would do. Always begin with it.
=== code
## CLUSTER BY (order_date)
Part of the definition of the table. You can change the column later with `ALTER TABLE ... CLUSTER BY (...)`. With partitions, you would have to write the whole table again.
## DESCRIBE DETAIL
One row about the table: format, place, number of files, and size. Divide the size by the number of files. If the result is far below 100 MB in a large table, `OPTIMIZE` helps.
## VACUUM ... DRY RUN
Lists the files that could go, and deletes nothing. Without `DRY RUN`, it really deletes them. `RETAIN 240 HOURS` would keep 10 days instead of 7.
=== try
## Can you still read the version before OPTIMIZE?
```sql
DESCRIBE HISTORY workspace.care_lab.orders;
SELECT * FROM workspace.care_lab.orders VERSION AS OF 2;
```
Yes: two rows, from the time before the third `INSERT`. The old files are still there. After a real `VACUUM`, some days later, this query would fail.
## OPTIMIZE a second time
```sql
OPTIMIZE workspace.care_lab.orders;
```
Look at the metrics: 0 files were added, and 0 were removed. There is nothing to do.
=== questions
## Why are many small files slow?
Each file must be opened, and that takes time, even for a few rows.
## Does OPTIMIZE change the result of a query?
No. The rows are the same.
## What do you lose with VACUUM?
Time travel to the versions that need the deleted files.
## Which column do you take for CLUSTER BY?
The one that your queries filter by most often.
