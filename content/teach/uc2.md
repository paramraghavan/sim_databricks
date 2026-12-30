=== idea
### The problem
The supplier sends a new file each day, into the same volume. On day 30 there are 30 files. If you load the whole folder each day, you have the first file 30 times. If you load only "today's file", you miss the one that came late last night.

You want this instead: **load every file exactly once, whenever it comes.** This is called an **incremental load**.

### Somebody has to remember
To do that, something must remember which files are done. `COPY INTO` does it for you. It keeps a list that belongs to the target table. On each run it compares the folder with the list, loads only what is missing, and adds it to the list.

```
the volume landing           the list of COPY INTO        what happens
orders_2026-03-01.csv        orders_2026-03-01.csv        skipped
orders_2026-03-02.csv        (not in it)                  loaded, and added to the list
```

So you can run the same statement every hour. If nothing is new, nothing happens. You already know the word for this: the load is **idempotent**.

### Three tools that read files

| Tool | Remembers what it loaded? | Use it for |
|---|---|---|
| `read_files` | No | A first look, or a single load |
| `COPY INTO` | Yes, with the table | Scheduled loads in SQL, up to some thousands of files |
| Auto Loader | Yes, in a checkpoint folder | Files that keep arriving, also millions. See the lesson about Auto Loader |

### Why Bronze is all text
The Bronze table has only `STRING` columns for the data. A text column accepts everything, so a strange value never stops the load. Deciding what is right is the work of the next layer.

### Two columns that aren't in the file
`source_file` and `loaded_at` say where a row came from, and when. They cost nearly nothing. When somebody asks "why is this number wrong?", they take you to the exact file in seconds.
=== steps
## Check that the volume is there
Do: Look at the box **Before you start** at the top of this page.
Happens: It says that everything is there, or it names what is missing.
Why: `COPY INTO` reads from a volume. It doesn't make one. The volume `landing` and the first file come from lesson 1.
## Load the file
Do: Click **Open the query**, and then **Run**.
Happens: `CREATE TABLE` makes the empty Bronze table. `COPY INTO` reads the new file, and adds 5 rows. The last result, `bronze_rows`, is 5.
Where: **Catalog**, `workspace`, `shop_demo`, `orders_bronze`.
Why: All 5 rows arrive, also the one with `abc` and the one that is there twice. Bronze doesn't judge.
## Load it again
Do: Click **Run** once more. Look at the result of `COPY INTO`.
Happens: `num_inserted_rows` is 0, and Bronze still has 5 rows.
Why: The file is on the list. A second run does no harm, so you can put this statement in a job, and repeat it after a failure without thinking.
## Look at a row
Do: Click **Catalog**, open `workspace`, `shop_demo`, `orders_bronze`, and look at the sample data.
Happens: Each row has the path of its file in `source_file`, and a time in `loaded_at`.
Why: The second file comes in lesson 5. Then you will see two different files in this column.
=== code
## COPY INTO ... FROM ( SELECT ... )
```
COPY INTO workspace.shop_demo.orders_bronze
FROM (
  SELECT order_id, ..., _metadata.file_path AS source_file,
         current_timestamp() AS loaded_at
  FROM '/Volumes/workspace/shop_demo/landing/'
)
```
The first line is the target. The path is the source: a whole folder, not one file. The `SELECT` in between can choose columns and add new ones. It can't join or group.
## _metadata.file_path
A hidden column that Spark has for every row that comes from a file. It isn't in `SELECT *`. You have to ask for it. There are also `_metadata.file_name`, `_metadata.file_size`, and `_metadata.file_modification_time`.
## FILEFORMAT and FORMAT_OPTIONS
`FILEFORMAT = CSV` says how to read the files. `'header' = 'true'` says that the first line has names, not data. Without it, the names would arrive as a row.
=== try
## Which file did the rows come from?
```sql
SELECT source_file, count(*) AS rows, min(loaded_at) AS loaded_at
FROM workspace.shop_demo.orders_bronze
GROUP BY source_file;
```
One line for each file. This is the first query to run when somebody says "yesterday's data is missing".
## Load a file twice on purpose
```sql
CREATE OR REPLACE TABLE workspace.shop_demo.copy_test (order_id STRING, amount STRING);

COPY INTO workspace.shop_demo.copy_test
FROM (SELECT order_id, amount FROM '/Volumes/workspace/shop_demo/landing/')
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true');

COPY INTO workspace.shop_demo.copy_test
FROM (SELECT order_id, amount FROM '/Volumes/workspace/shop_demo/landing/')
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true')
COPY_OPTIONS ('force' = 'true');

SELECT count(*) FROM workspace.shop_demo.copy_test;
DROP TABLE workspace.shop_demo.copy_test;
```
`force` tells `COPY INTO` to forget its list, so every row is there two times. Use it only with an empty table. This test has its own table, so your Bronze stays right.
=== questions
## The job runs twice by mistake. What is in Bronze?
The same as after one run. `COPY INTO` skips files that it has loaded before.
## The supplier corrects a file, and sends it again with the same name. What happens?
Nothing. `COPY INTO` skips it, because it knows the file already. Ask for a new file name for each delivery. It is the safer habit with every tool.
## The volume doesn't exist. What does COPY INTO do?
It stops with an error. Make the volume first with `CREATE VOLUME`, and put a file into it.
## When do you change from COPY INTO to Auto Loader?
When there are very many files, when they arrive all day, or when new columns appear often.
