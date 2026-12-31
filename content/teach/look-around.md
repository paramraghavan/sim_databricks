=== idea
### Databricks writes a diary about itself
Every query, every job run, and every use of a table is noted. You find these notes in normal tables, in the catalog `system`. You ask them questions with SQL, like any other table:

| Table | Answers |
|---|---|
| `system.information_schema.columns` | Which tables have a column like this? |
| `system.access.table_lineage` | Who reads this table? What is it made from? |
| `system.lakeflow.job_run_timeline` | Which jobs failed? |
| `system.query.history` | Which queries were slow? |

There is also `system.billing.usage`, with what everything costs. It isn't in this lab, because the lab costs nothing.

### Lineage
**Lineage** is the way of the data: from which tables was this one made, and which ones use it? Databricks notes it by itself while queries run. You need it in two situations:

- **Backwards:** a number in a report is wrong. Which tables is it made from?
- **Forwards:** you want to change or drop a column. Whom will it hurt?

A table that nobody has read for months can perhaps go. But ask first. Some reports run only once a year.

### Who can see this?
In a real workspace, not everybody may read the system tables. An administrator gives you the rights. Some of the tables also show new entries only after some time.
=== steps
## Find a column, and see who reads a table
Do: Click **Open the notebook**, and run the first cell. It has three queries.
Happens: First, a list of all tables with a column like `customer`. Then the command that would make the table `sales` again. Then who has read this table: notebooks, queries, and jobs.
Why: This is how you learn to know a workspace that somebody else built.
## Runs that failed
Do: Run the next cell.
Happens: The failed runs of the last day. If you did lesson 11 today, and made the job fail without repairing it, you see it here. Otherwise the list is empty, and that is a good result.
Why: One query for all of the jobs. You don't have to open each one.
## The slowest queries
Do: Run the last cell.
Happens: The 20 slowest statements of the last day, with their time in seconds.
Why: If you want to save time or money, begin at the top of this list. A query that takes 2 seconds and runs 5000 times a day may matter more than one that takes 5 minutes.
## Compare with the page
Do: Click **Catalog**, open `workspace`, `scripts_lab`, `sales`, and look at **Lineage**.
Happens: The same information, as a list on the page.
Why: Use the page for one table. Use SQL when you have the same question for many tables.
=== code
## ILIKE '%customer%'
`LIKE` compares text with a pattern. `%` stands for anything. `ILIKE` does the same, and doesn't care about large and small letters.
## WITH job_names AS (...)
A **common table expression**, or CTE: a query with a name, that is used in the next part. It makes long queries readable from the top to the bottom. Here it finds the newest name of each job, because a job can be renamed.
## GROUP BY ALL
Groups by every column that isn't inside a function such as `count` or `max`. You don't have to write the list twice.
=== try
## Which statements ran most often?
```sql
SELECT left(statement_text, 60) AS statement, count(*) AS runs, sum(total_duration_ms) / 1000 AS seconds
FROM system.query.history
GROUP BY ALL
ORDER BY seconds DESC
LIMIT 10;
```
This shows the total time of a statement, and not only one run.
## List every table, with its comment
```sql
SELECT table_schema, table_name, table_type
FROM system.information_schema.tables
WHERE table_catalog = 'workspace'
ORDER BY ALL;
```
A list of everything in one catalog. With such lists you can also count the tables of each schema: use `count(*)` and `GROUP BY table_schema`.
=== questions
## You want to rename a column. What do you check first?
The lineage: who reads this table? Then ask these people.
## Where do you see failed jobs of all teams in one place?
In `system.lakeflow.job_run_timeline`, if you have the right to read it.
## Does somebody have to write the lineage by hand?
No. Databricks notes it while queries run.
