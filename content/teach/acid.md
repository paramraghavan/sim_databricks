=== idea
### Storage knows only files
Cloud storage such as S3 can save one file safely. It can't save five files as one change. A database can: it puts changes into a **transaction**, which happens completely or not at all.

Delta Lake adds this with its **log**:

1. Write the new Parquet files. Nobody sees them yet.
2. Check whether somebody else has changed the same data.
3. Add **one** entry to the log. It says which files are new, and which ones no longer count.

Step 3 is the **commit**. This is the moment when the change counts. Before it, nothing has happened. After it, everything has.

### ACID, one letter at a time

| Letter | The promise | In the shop | How Delta does it |
|---|---|---|---|
| **A**tomic | All of the change, or nothing | A load of 10,000 orders fails at row 9,000. The table has none of them | No entry in the log, no change |
| **C**onsistent | The rules of the table always hold | An order with the amount -40 is refused | Types, `NOT NULL`, and `CHECK` are tested before the commit |
| **I**solated | You don't see the unfinished work of others | A report that starts during a load sees the table from before | Each query reads one finished version |
| **D**urable | A finished change stays | The cluster stops. The orders are still there | Files and log are in cloud storage |

### Two people change the same row
In many databases, the second person **waits** (pessimistic: lock first). In Delta, **nobody waits**. Both begin. At the commit, Delta checks: the first one is saved, and the second one gets an error and must try again. This is called **optimistic concurrency**. It works well when people rarely change the same rows.

So let only one job write to a table, keep each change short, and let the job try again after an error. Two jobs that only **add** rows normally don't disturb each other.

### Is it like PostgreSQL?

| Question | PostgreSQL | Delta on Databricks |
|---|---|---|
| What is one transaction? | One or many statements, on any tables | By default, one statement on one table. `BEGIN ATOMIC ... END` can group more |
| Does a primary key stop duplicates? | Yes | No. It is only information. `NOT NULL` and `CHECK` are enforced |
| Are there indexes? | Yes | No. Queries are fast because they skip files |
| What is it made for? | Thousands of tiny changes | Large loads, and large questions |

### Is every table a Delta table?
By default yes, but not always:

- An **Iceberg** table has a log of its own, and transactions too.
- An external table on plain CSV, JSON, or Parquet has no log, and none of these promises.
- A view stores only its query.

### What ACID doesn't do
- It protects the write, and not the meaning. A wrong price commits perfectly well.
- It covers one table. Silver and Gold can disagree for some minutes.
- It can't know that a second run is a repeat. A plain `INSERT` that runs twice adds the rows twice.
- It covers only tables. Never delete or rename files in the folder of a table.
=== steps
## Make a table with two rules
Do: Click **Open the notebook**, and run the first code cell.
Happens: A table with one order. `order_id` can't be empty, and `amount` can't be negative.
Where: **Catalog**, `workspace`, `acid_lab`, `orders`.
Why: These two rules are the C in ACID.
## A: all or nothing
Do: Run the next cell. It adds three orders, and the last one is wrong.
Happens: The error `DELTA_VIOLATE_CONSTRAINT_WITH_VALUES`. **This is right.** Below it, the count is still 1.
Why: The first two rows were good. They aren't in the table either, because they belong to the same change.
## Look into the log
Do: Run the next cell.
Happens: The files of the log, one for each version, and what is in the last one: `add` with the name of a Parquet file.
Why: This small text file **is** the commit. A Parquet file that no log entry names doesn't count.
## I: a reader sees one finished version
Do: Run the next cell. It reads the table before and after a change.
Happens: Version by version: 1 order, and then 2 orders.
Why: A report that began at the old version goes on with it. It never sees a half-finished table.
## Two writers at the same moment
Do: Run the last cell. Two threads update the same row at the same time.
Happens: At least one is `saved`. Often the other one gets `ConcurrentAppendException`, or a similar name. If both say `saved`, one was finished before the other began. Run the cell again.
Why: Nobody waited. The second one had read an old version, so Delta refused it. In a job, one retry solves this.
=== code
## ADD CONSTRAINT ... CHECK
A rule for each row. Delta checks it before each commit, for everybody who writes.
## threading.Thread
Python runs the two updates at the same time. You only need this here, to play two people.
## The path of the log
The notebook asks `DESCRIBE DETAIL` for the folder of the table. In real Databricks you can't open the folder of a managed table like this, and you don't need to.
=== try
## A repeat isn't an error
```sql
INSERT INTO workspace.acid_lab.orders VALUES (7, 70.00);
INSERT INTO workspace.acid_lab.orders VALUES (7, 70.00);
SELECT order_id, count(*) AS times FROM workspace.acid_lab.orders GROUP BY order_id;
DELETE FROM workspace.acid_lab.orders WHERE order_id = 7;
```
Order 7 is there twice, and Delta didn't complain. Both changes were correct. With `MERGE` on `order_id`, it would be there once.
## Read the history
```sql
DESCRIBE HISTORY workspace.acid_lab.orders;
```
The load that failed isn't in the list. For the table, it never happened.
=== questions
## S3 only stores files. Where do the transactions come from?
From the log of Delta. New files count only when one entry in the log names them, and this entry is written in one step.
## Two jobs change the same row. Who waits?
Nobody. One is saved. The other gets an error, and must run again.
## Does a primary key stop duplicates on Databricks?
No. It is only information. Remove duplicates with `row_number()`, and load with `MERGE`.
## A task adds 100 orders, commits, and loses its connection. The job runs it again. How many rows are there?
200 with a plain `INSERT`. 100 with a `MERGE` on the key.
## Can Delta be the database of a checkout?
No. It isn't made for thousands of tiny changes. Use PostgreSQL, or Lakebase inside Databricks.
