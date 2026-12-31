=== known
| You know | In Databricks |
|---|---|
| Hive metastore: `database.table` | Unity Catalog: `catalog.schema.table`. A schema is a database, and a catalog is one box around it |
| A folder on S3, HDFS, or a disk | A **volume**: a folder with a name, and with permissions |
| "Which path was it?" | The page **Catalog** shows every table and every file |
=== idea
### Code is in Workspace. Data is in Catalog.
![The page Workspace holds notebooks. The page Catalog holds catalogs, then schemas, and then tables and volumes](/static/img/l-places.svg)

Everybody looks for a new table on the wrong page once, because one word has two meanings: the **page** Workspace, and the **catalog** `workspace`.

At the start there are two catalogs. `workspace` is yours. `samples` has practice data that you can read, but not change.
=== steps
## Make a schema, a volume, and a table
Do: Click **Open the query**. It opens in the **SQL editor**, the page for SQL without a notebook. Click **Run**.
Happens: The schema `first_steps` is made in the catalog `workspace`. In it you get the volume `my_files`, and the table `my_table` with two rows.
Where: Click **Catalog**. In the tree, open `workspace`, and then `first_steps`. If you don't see it, load the page again.
Why: The order matters. First the schema, and then what goes into it. Each `CREATE` names the full way.
## Find the volume
Do: Click **Catalog**, then `workspace`, then `first_steps`, and then `my_files`.
Happens: The page shows the path of the volume. It has no files yet.
Where: The path is `/Volumes/workspace/first_steps/my_files`. The files are in the folder `data/volumes/workspace/first_steps/my_files` of the lab.
Why: You need this path in every query that reads files. Copy it from here, and you don't make a spelling mistake.
## Find the table
Do: In the same tree, click `my_table`. Look at the tabs.
Happens: You see its columns, some rows, its history, and who may use it.
Why: A table has all of this because it is a Delta table. A volume doesn't have a history.
## Look into samples
Do: In the tree, open `samples`, then `nyctaxi`, and click `trips`. Click the tab **Sample data**.
Happens: You see taxi trips. The line under the name says that the simulator made this table.
Where: Its files are in the folder `data/warehouse/samples__nyctaxi.db`. You never have to look there.
Why: This table is ready for your first questions. Most lessons make their own tables, and don't touch it.
=== more
## The catalog samples: who made it, and why
When you open the page **Catalog** for the first time, there are two:

| Catalog | What it is for | Who fills it |
|---|---|---|
| `workspace` | Your own schemas, tables, and files | You |
| `samples` | Data to practise with. You can read it, but not change it | The simulator |

**How is samples created?** At the first start, the simulator makes three small tables by itself. The rows are invented, so nobody's data is in them. The names and columns follow the samples of Databricks, so the same query works there, with other numbers.

| Table | What is in it |
|---|---|
| `samples.nyctaxi.trips` | 6,000 taxi trips in New York: time, distance, fare, and the zip codes |
| `samples.tpch.customer` | 300 customers of a shop |
| `samples.tpch.orders` | 3,000 orders of these customers |

**Why is it there?** You can ask a question in the first minute, before you have loaded anything. And you can't break it: if you try to change a row, you get the error that the catalog is read-only. To play with changes, copy a table into `workspace` first.

In Databricks, the catalog `samples` is there from the beginning, too. Databricks provides it, and it has more tables. Other catalogs, such as `shop`, appear here when a lesson creates them.
## What can be in a schema?
| Object | What it is |
|---|---|
| **Table** | Rows and columns that are stored |
| **View** | A saved query. It stores no rows |
| **Volume** | A place for files |
| **Function** | Logic that you can use in SQL |
## Where is it really?
A catalog is a list of names. The data itself is in storage. For each name, the catalog knows the place:

| | In Databricks | In this lab |
|---|---|---|
| Files of a table | A folder in cloud storage | `data/warehouse/workspace__shop_demo.db/...` |
| Files of a volume | A folder in cloud storage | `data/volumes/workspace/shop_demo/landing/` |

You normally don't need the real place. Use the name of the table, or the path that begins with `/Volumes/`. Then the permissions work, and your code still works if the storage moves.
## The default place
If you write only `prices`, Spark looks in the current catalog and the current schema. That is short, but it can be the wrong place. In code that you keep, always write all three parts.
=== code
## CREATE SCHEMA IF NOT EXISTS workspace.first_steps
Two parts: the catalog and the schema. Older texts say **database** instead of schema. It is the same thing.
## CREATE VOLUME IF NOT EXISTS workspace.first_steps.my_files
Three parts, like a table. If the schema isn't there, you get the error `SCHEMA_NOT_FOUND`.
## CREATE OR REPLACE TABLE ... AS SELECT * FROM VALUES
`VALUES` makes a small table from what you type. It is good for tests and examples. `AS v(id, note)` gives names to the columns.
=== try
## Find the same things with SQL
Click **SQL editor**, then **New**, and run the code below.
```
SHOW SCHEMAS IN workspace;
SHOW TABLES IN workspace.first_steps;
SHOW VOLUMES IN workspace.first_steps;
```
Three lists. They are the same as the tree.
On some days you only have a notebook. Then these three commands answer "Where is it?".
## Use a short name
```sql
USE workspace.first_steps;
SELECT current_catalog(), current_schema();
SELECT * FROM my_table;
```
After `USE`, one part is enough. Now run `USE workspace.default;` and then `SELECT * FROM my_table`. You get `TABLE_OR_VIEW_NOT_FOUND`. The table is still there. You are only in another place.

## Copy a sample table, and change it
```sql
CREATE OR REPLACE TABLE workspace.first_steps.my_trips AS
SELECT * FROM samples.nyctaxi.trips LIMIT 100;

UPDATE workspace.first_steps.my_trips SET fare_amount = 0;
```
This works, because the copy is yours. Now try the `UPDATE` with `samples.nyctaxi.trips`. You get `PERMISSION_DENIED`.

## Make a view, and compare
```sql
CREATE OR REPLACE VIEW workspace.first_steps.my_view AS
SELECT note FROM workspace.first_steps.my_table WHERE id = 1;

SELECT * FROM workspace.first_steps.my_view;
```
The view is in the tree, next to the table. It stores no rows. When you read it, its query runs.
=== questions
## You ran CREATE VOLUME workspace.shop_demo.landing. Where do you find it?
On the page **Catalog**: open `workspace`, then `shop_demo`, then `landing`. Not on the page **Workspace**.
## What is on the page Workspace?
Notebooks. Code, and not data.
## What is the catalog samples, and can you change it?
Tables to practise with, such as taxi trips. The simulator makes them at the first start, and in Databricks they are provided. You can read them, but not change them. Copy a table into your own catalog if you want to change it.
## What is the path of the volume shop.bronze.landing?
`/Volumes/shop/bronze/landing/`
## You get TABLE_OR_VIEW_NOT_FOUND, but the table exists. What do you check?
The full name. Perhaps you wrote a short name, and are in another schema. Perhaps there is a spelling mistake.
