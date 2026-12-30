=== idea
### One system can't do everything well
The database behind the checkout of a shop makes many tiny changes, very fast. A report that adds up five years of sales reads millions of rows at once. If both use the same database, a large report slows down the checkout. So companies added more systems, one after the other:

| System | Good at | In the shop |
|---|---|---|
| **Operational database** | Many small, safe changes | PostgreSQL records order 101 |
| **Data warehouse** | Fast reports on clean tables | Finance compares the sales by month |
| **Data lake** | Cheap storage for files of any kind | Click logs, photos, files of suppliers |
| **Lakehouse** | Tables like in a warehouse, on the storage of a lake | Reports and machine learning use the same table |

### Data lake + data warehouse = lakehouse
A plain lake has a weakness: it knows files, and no tables. A lakehouse adds two layers on top of the same cheap files:

```
SQL, Python, dashboards, machine learning
Unity Catalog    names, permissions, lineage
Delta Lake       a log that turns files into tables
Cloud storage    S3, Azure storage, or Google Cloud Storage
```

| What happens | Plain files | Lakehouse |
|---|---|---|
| A load fails halfway | Some new files stay, and reports count them | Readers still see the old table |
| One price changes | You write the file again yourself | You run `UPDATE` |
| A bad load spoils the table | You need your own copy | You go back to an older version |
| Who may see the emails? | Rules for files and folders | Rules for tables, rows, and columns |

Before, many companies had a lake **and** a warehouse, with a copy every night. At 11 o'clock, the two showed different prices. "One copy" is the main gain of a lakehouse.

### Storage and compute are separate
The tables are files in cloud storage. The computers that read them can be stopped, and nothing is lost. Two teams can read one table with their own computers, and don't slow each other down.

### When do you check the data?

| Approach | How it works | The amount `abc` arrives |
|---|---|---|
| **Schema-on-read** | Save now, and decide about the types later | It is saved. You find the problem when you read |
| **Schema-on-write** | The table has fixed types | The write is refused |

A lakehouse uses both: loose in Bronze, so that nothing is lost, and strict in Silver, so that people can rely on it.

### Names of architectures
You will hear these names in meetings. They answer three different questions, so one company can use several of them.

| Name | The idea | Watch out |
|---|---|---|
| *Where is the data?* Lake, warehouse, lakehouse | See above | |
| *How is it processed?* **Medallion** | Raw, clean, ready to use | A layer needs a reason |
| **Lambda** | A slow, exact path and a fast path, side by side | The same rule lives in two places. It has nothing to do with AWS Lambda |
| **Kappa** | Only one path, a stream. Replay the old events when a rule changes | You can replay only what you kept |
| *Who owns it?* **Data mesh** | Each team offers its data to others as a product | It is about people. A tool can't solve it |
| **Data fabric** | One way to find and use data that stays in many systems | Companies use the name loosely. Ask what they mean |

Not sure? Begin with a lakehouse and Medallion layers.

### When you don't need one
A small company with one database and five reports is fine without a lakehouse. And a lakehouse doesn't replace the database of the checkout.
=== steps
## Make the same table twice
Do: Click **Open the notebook**, and run the first code cell.
Happens: Two tables with the orders 101 and 102. One is only a folder of Parquet files. The other is a Delta table.
Where: **Catalog**, `workspace`, `lake_lab`. The tables are `orders_files` and `orders_delta`.
Why: From the outside they look the same. The next cells show the difference.
## Change a price
Do: Run the next two cells.
Happens: The table of plain files refuses the `UPDATE`: `UPDATE TABLE is not supported`. **This is right.** The Delta table changes the price to 120.
Why: A Parquet file can't be changed. Delta writes a new file, and notes in its log which files count.
## Play a load that fails halfway
Do: Run the next cell. It puts an extra file into both folders, as a job does that stops in the middle.
Happens: The folder of files now has 3 orders. The Delta table still has 2.
Why: Delta reads only the files that are in the log. This is the reason why reports on a lake were sometimes wrong, and nobody knew why.
## Go back in time
Do: Run the last cell.
Happens: The Delta table with the old price of 100.
Why: The old files are still there, and the log knows them. A plain folder has no history.
=== code
## USING PARQUET, USING DELTA
`USING` says in which form a table is kept. Without it, you get Delta. So in daily work, you leave it out.
## _delta_log
The folder with the log, next to the Parquet files. Each change adds one small file to it. The lesson [ACID](#/learn/acid) opens this folder.
=== try
## Ask a table what it is
```sql
DESCRIBE DETAIL workspace.lake_lab.orders_files;
DESCRIBE DETAIL workspace.lake_lab.orders_delta;
```
Look at `format`. If it says `parquet`, don't expect `UPDATE`, `MERGE`, or time travel to work.
## Turn a Parquet table into Delta
```sql
CREATE OR REPLACE TABLE workspace.lake_lab.orders_saved AS
SELECT DISTINCT * FROM workspace.lake_lab.orders_files;
UPDATE workspace.lake_lab.orders_saved SET amount = 120 WHERE order_id = 101;
SELECT * FROM workspace.lake_lab.orders_saved ORDER BY order_id;
```
Copy it, and compare. The old table stays as it is until you are sure.
=== questions
## What is the difference between a data lake and a lakehouse?
A lake stores files. A lakehouse adds tables on top of the files, with transactions, fixed types, history, and access rules.
## Why not run the reports on the database of the checkout?
Large reports compete with the customers for the same computer. They also often need data from several systems.
## What does "separate storage and compute" give you?
You can stop the computers without losing data, and each team can have its own computers on the same tables.
## Lambda or Kappa: what is the difference?
Lambda has a batch path and a fast path. Kappa has only one path, a stream, and replays old events when a rule changes.
