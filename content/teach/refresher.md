=== idea
### Who this is for
You have an interview tomorrow, or you come back to Databricks after a year. This page is the whole training on one page. Speak each answer aloud for about one minute: the answer, the reason, an example, and the limit. If you can't, the link takes you back to the lesson.

### The training in eight lines

| Idea | What to remember | Lesson |
|---|---|---|
| Data lake + data warehouse = lakehouse | Cheap files, and tables that you can trust | [Lakehouse](#/learn/lakehouse) |
| Parquet files + log = Delta table | Transactions, `UPDATE`, `MERGE`, old versions | [ACID](#/learn/acid) |
| Bronze, Silver, Gold | As it came, then correct, then ready to use | [Medallion](#/learn/medallion) |
| Unity Catalog | One place for names, rights, and lineage | [Rights](#/learn/uc9) |
| Compute is separate from storage | Stop the computers, and keep the data | [Compute](#/learn/compute) |
| Load only what is new | Auto Loader for files, connectors for databases | [Ingestion](#/learn/ingest) |
| Lazy plans, partitions, shuffles | Fewer rows moved means faster | [Spark](#/learn/ps-lazy) |
| Safe to run twice | `MERGE`, or replace a day | [Production](#/learn/production) |

### New names for old products
Old job descriptions and videos still use the names on the left.

| Old name | Name now (December 2026) |
|---|---|
| Delta Live Tables, DLT | Lakeflow pipelines |
| APPLY CHANGES | AUTO CDC |
| Databricks Workflows | Lakeflow Jobs |
| Databricks Asset Bundles | Declarative Automation Bundles |
| SQL endpoint | SQL warehouse |
| Delta Sharing | OpenSharing |
| Lakeview dashboards | AI/BI dashboards |
| Repos | Git folders |
| Community Edition | Free Edition |

### Old habits, and what to do now

| Before | Now |
|---|---|
| Mount S3 at `/mnt/...` | Volumes and external locations |
| Tables in `hive_metastore` | Unity Catalog, with three names |
| Partition every table by date | `CLUSTER BY` for new tables |
| Choose a cluster for each job | Try serverless first |
| `df.cache()` everywhere | Save a table if you need the result again |

### People often say ... but

| People say | What is true |
|---|---|
| "Time travel replaces SCD2" | Old versions go after some days. SCD2 keeps the history in the table |
| "A primary key stops duplicates" | It is only information |
| "The job is green, so the data is right" | Green only means that there was no error |
| "`DELETE` removes personal data" | The old files stay until `VACUUM` |
| "Our connector catches deletes" | A query-based one misses them |
| "ACID covers my whole pipeline" | It covers one change of one table |
| "More machines make it faster" | Not if one task waits for one large key |

### Words that are easy to mix up

| These two | The difference |
|---|---|
| Workspace, and the catalog `workspace` | A place for people and notebooks. A box for data |
| Data warehouse, SQL warehouse | A system for reports. A computer for SQL |
| Pipeline, job | Keeps tables up to date. Says when things run |
| Volume, table | Files. Rows and columns |
| Checkpoint of a stream, `checkpoint()` | A bookmark. A way to shorten a plan |
| Partition of a table, partition in Spark | A folder on disk. A piece of the data in memory |
| `OPTIMIZE`, `VACUUM` | Joins small files. Removes old files |
=== steps
## Ten questions in ten minutes
Do: Open **Test yourself** at the end of this page. Say each answer aloud before you open it.
Happens: You find out which topics are easy for you, and which aren't.
Why: You only know that you know it when you can say it. Reading feels like knowing, and it isn't the same.
## Write the query that everybody asks for
Do: Click **Open the notebook**. In the first task, keep the newest row for each order. Write your own code below, before you open the solution in the next cell.
Happens: Two rows: 101 is `paid`, and 102 is `new`.
Why: "Remove the duplicates, and keep the newest" is probably the most common task in interviews, and at work too.
## Load it so that a repeat does no harm
Do: Do the second task, a `MERGE`. Then run the solution twice.
Happens: Two rows, both times.
Why: Say the word: this load is **idempotent**.
## Running total, and the share of the whole
Do: Do the third task, with a window.
Happens: The running total is 100, 150, and 220. The shares are 45.5, 22.7, and 31.8 percent.
Why: It shows that you know the difference between `GROUP BY`, which makes rows fewer, and a window, which keeps them.
## Find what is missing
Do: Do the last task.
Happens: One customer: Cy, who has no order.
Why: Use `left_anti`, or `NOT EXISTS`. With `NOT IN`, one `NULL` returns nothing.
=== code
## row_number() OVER (PARTITION BY order_id ORDER BY seq DESC)
For each order, the newest row gets number 1. Say this sentence in an interview, and then write it.
## WHEN MATCHED AND s.seq > t.seq
Changes a row only if the new one is really newer. So a late file does no harm.
## sum(amount) OVER ()
The total of all rows, next to each row. An empty window means: everything.
=== try
## Explain a slow job aloud
Say what you would do. Then compare: "I open the Spark UI, and look for the slowest stage. If one task takes much longer than the others, it is skew: I count the rows for each key. If all tasks are slow, I look at the spill, the size of the shuffle, and the number of files. I change one thing, and compare the same stage again."
## Explain an incremental load aloud
Compare with this: "I read only what is new, and keep the newest row for each key. Then I use `MERGE`, and update only if the new row is newer. So a repeated or late row does no harm. I save how far I have read only after the write has worked. For deletes, the source must send them. If it doesn't, I compare the keys from time to time."
## Explain an out-of-memory error aloud
Compare with this: "First I ask where: in the driver, or in an executor. In the driver it is often `collect` or `toPandas` on a large table. In an executor it is often skew, or partitions that are too large. I repair the cause first, and add memory last."
=== questions
## What is a lakehouse?
Tables on cheap files in cloud storage. A log next to the Parquet files gives transactions and old versions, and a catalog gives names and rights. So reports and machine learning use one copy of the data.
## Explain Bronze, Silver, and Gold with an example.
Bronze keeps each event of an order as it came. Silver has one clean row for each order. Gold answers a question, such as the sales of each day. If a rule was wrong, I repair it, and build Silver again from Bronze.
## Auto Loader or COPY INTO?
Both remember which files they have loaded. `COPY INTO` is fine for simple loads in SQL. For many files, or columns that change, Auto Loader is better.
## Streaming table or materialized view?
A streaming table handles each new row once. A materialized view keeps the result of a query correct, also when old rows change.
## SCD type 1 or type 2?
Type 1 replaces the old value. Type 2 closes the old row with an end date, and adds a new one. I choose type 2 only if somebody needs the old value. You can't add the history later.
## Two jobs write to the same Delta table. What happens?
Nobody waits. Delta checks at the commit. If both changed the same data, one gets an error and must run again. Two jobs that only add rows normally don't disturb each other.
## Somebody has SELECT on a table, and still gets an error. Why?
`USE CATALOG` or `USE SCHEMA` is missing.
## What is a shuffle, and why is it slow?
Rows with the same key must come to the same machine, so the data goes over the network. I filter early, and broadcast small tables, so that less data moves.
## What is a watermark?
It says how long a stream waits for late events. After that, Spark can forget the old state, and the memory stays small.
## What do you check before you run a job on all of the data?
The number and size of the files, the largest key and the `NULL` keys of the join, the number of rows that it will return, and the plan. Then I run one day.
