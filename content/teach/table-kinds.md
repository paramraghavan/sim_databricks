=== idea
### All of them answer a SELECT
A report doesn't know whether it reads a table or a view. The difference is **when the work is done**, and who looks after the data.

| Kind | When is the work done? | Use it for |
|---|---|---|
| **Table** | When your job writes to it | Data that you change yourself |
| **View** | Each time somebody reads it. It stores no rows | A short name for a quick query, or to hide columns |
| **Temporary view** | The same, but only for you, and only until the session ends | Steps in a notebook |
| **Materialized view** | At each refresh. The result is stored | A slow total that many people read |
| **Streaming table** | At each refresh, and only for the new rows | Files and events that are only added |

An example: the daily total takes 40 seconds, and 200 people open it each morning. With a view, the work can be done 200 times. With a materialized view, it is done once.

Not sure? Bronze: a streaming table. Gold: a materialized view. Your own job writes the rows: a normal table.

### Managed or external?

| Kind | Who looks after the files? | After DROP TABLE |
|---|---|---|
| **Managed** | Unity Catalog. This is the default | The files go too, after some days. `UNDROP TABLE` brings the table back, normally for 7 days |
| **External** | You. You gave a `LOCATION` | The files stay. Only the name is gone |

Take a managed table. Take an external one only if other tools must write to the same files. To reach your own bucket, an administrator makes an **external location** and a **storage credential**. So you need no passwords in your code.

### Older workspaces: the Hive metastore
Before Unity Catalog, each workspace had its own list of tables, the **Hive metastore**. You may still see names such as `hive_metastore.silver.orders`, and paths such as `/mnt/...`.

| Question | Hive metastore | Unity Catalog |
|---|---|---|
| The name of a table | Two parts: `silver.orders` | Three parts: `shop.silver.orders` |
| Where do the rules apply? | In one workspace | In every workspace that is connected |
| Rules for rows and columns | Mostly with extra views | Row filters and column masks |
| Lineage | No | Yes |

To move: list the tables, make the catalogs and groups, copy the tables, change the names and paths in the code, and compare the counts before you switch.
=== steps
## Make a table, a view, and a stored result
Do: Click **Open the query**, and click **Run**.
Happens: A table with two orders, a view on it, and a second table with the stored total. The total is 150 in both.
Where: **Catalog**, `workspace`, `kinds_lab`: `orders`, `total_view`, and `total_stored`.
Why: `total_stored` plays a materialized view here. A real one lives in a pipeline: you make one in lesson [6](#/learn/uc6).
## Change the table, and compare
Do: Look at the result after the `INSERT`.
Happens: The view says 200. The stored total still says 150.
Why: The view runs its query now. The stored result is as old as its last refresh.
## Refresh
Do: Look at the last result.
Happens: Both say 200.
Why: Each stored result needs somebody who refreshes it: a job, or a pipeline.
## Look at the view in the catalog
Do: Click **Catalog**, then `workspace`, `kinds_lab`, `total_view`.
Happens: The page says that this is a view, and shows its query.
Why: Ask this question first when you take over somebody's work: is it a table, or a view?
=== code
## CREATE OR REPLACE VIEW
Saves the query under a name. No rows are copied, so it takes no time.
## USING CSV LOCATION '...'
This is an external table: you say where the files are. You try it below.
=== try
## An external table, and what DROP leaves behind
```sql
CREATE VOLUME IF NOT EXISTS workspace.kinds_lab.files;
CREATE TABLE workspace.kinds_lab.ext_orders (order_id INT, amount INT)
USING CSV LOCATION '/Volumes/workspace/kinds_lab/files/ext_orders';
INSERT INTO workspace.kinds_lab.ext_orders VALUES (1, 100);
DROP TABLE workspace.kinds_lab.ext_orders;
LIST '/Volumes/workspace/kinds_lab/files/ext_orders';
```
The table is gone, and the CSV file is still there. With a managed table, the files belong to the table. One difference: real Databricks doesn't let you put a table into a volume. There you give a path in your own bucket.
## A temporary view
Run both lines together, in one query:
```sql
CREATE OR REPLACE TEMPORARY VIEW large_orders AS SELECT * FROM workspace.kinds_lab.orders WHERE amount > 60;
SELECT * FROM large_orders;
```
Then open a new query, and run only the second line. It fails, because the view belongs to the first session.
=== questions
## Does a view copy the data?
No. It saves only the query. Each read runs it again.
## View or materialized view for a slow total that many people open?
A materialized view. The work is done once, at the refresh.
## You drop a managed table and an external table. What happens to the files?
Managed: they go too, after some days, and `UNDROP` can help until then. External: they stay.
## What are the main gains of Unity Catalog compared with the Hive metastore?
One place for the permissions of all workspaces, lineage, and rules for rows and columns.
