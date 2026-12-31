=== idea
### Three formats

| Format | Stores types? | Can you read it with your eyes? | Use it for |
|---|---|---|---|
| **CSV** | No, everything is text | Yes | Exchange with other people, and Excel |
| **JSON** | Partly: numbers, text, lists | Yes | Data from websites and programs, with nested parts |
| **Parquet** | Yes | No | Everything that Spark reads again |
| **Delta** | Yes | No | Tables whose rows change, or into which several jobs write |

Parquet stores the data **by column**, and not by row. If a query needs 2 of 50 columns, Spark reads only these two. It also stores the smallest and the largest value of each block, so that whole blocks can be skipped. And it is compressed. So the same data is often much smaller and faster than in CSV. A Delta table is made of Parquet files, plus the log.

### Spark writes folders, not files
When you write to `orders_csv`, you get a **folder** with this name. In it there is one file for each partition, such as `part-00000-....csv`, because each partition is written by its own task. To read it, give Spark the folder. A file with the name `_SUCCESS` says that the write is complete.

### Give the schema
A **schema** is the list of the columns with their types. Spark can guess it (`inferSchema`), but then it reads the file twice, and the guess can change from one day to the next: a column with only numbers today can have a letter tomorrow. For a load that runs every day, write the schema down.

### What to do with a row that doesn't fit

| Mode | A bad row |
|---|---|
| `PERMISSIVE` (normal) | The bad values become `NULL`. You can keep the original line in an extra column |
| `DROPMALFORMED` | The row disappears without a word |
| `FAILFAST` | The load stops |

Use `PERMISSIVE` with the extra column, and look at it.

### What if the target already exists?

| Save mode | What it does |
|---|---|
| `errorifexists` (default) | Stops |
| `append` | Adds rows. A repeat adds them twice |
| `overwrite` | Replaces **everything** |
| `ignore` | Does nothing |
=== steps
## Make a volume
Do: Click **Open the notebook**, and run the first cell.
Happens: You get the schema `pyspark_lab`, and in it the volume `files`.
Where: **Catalog**, `workspace`, `pyspark_lab`, `files`.
Why: Files need a place that Spark can reach. Lesson 4 explains what a volume is.
## Write three formats
Do: Run the next two cells.
Happens: The six orders are saved as CSV, JSON, and Parquet. The folder has a random name, so you can run the cell again without mixing the results.
Why: Open **Catalog**, `workspace`, `pyspark_lab`, `files`, and look at the folders. You see the `part-` files.
## Read them back
Do: Run the next cell.
Happens: All three give the same orders. CSV and JSON needed the schema. Parquet didn't.
Why: Parquet has the types inside the file.
## Set bad rows aside
Do: Run the cell under **Set bad rows aside**.
Happens: 2 good rows, and 1 bad row, with its original text in `_corrupt`.
Why: The value `not-a-date` can't be a date. Without the extra column you would only see `NULL`, and you wouldn't know whether the value was missing or wrong.
## One folder for each month
Do: Run the next cell, and look at the folder in the catalog.
Happens: There are folders with the names `order_month=2025-03` and `order_month=2025-04`. The query for March returns 3 orders.
Why: Spark opens only the folder for March. This is called **partition pruning**. On Databricks you rarely do this by hand any more. For Delta tables, `CLUSTER BY` is recommended, because you avoid many tiny files.
## Where did a row come from?
Do: Run the last cell.
Happens: Each row shows its file.
Why: You know `_metadata` from lesson 5. It works for every format.
=== code
## write.mode("overwrite")

| Mode | If the folder is already there |
|---|---|
| `errorifexists` (normal) | Stop with an error |
| `overwrite` | Replace everything |
| `append` | Add new files to it |
| `ignore` | Do nothing |

`append` isn't idempotent: a second run adds everything again.
## .schema("order_id INT, amount DECIMAL(10,2)")
You can write a schema as text, in the same form as in `CREATE TABLE`. It is shorter than the Python classes, and people who know SQL can read it.
## columnNameOfCorruptRecord
The name of the extra column for the original line. It must also be in the schema, as `STRING`. Otherwise Spark can't fill it.
## partitionBy("order_month")
Makes one folder for each value. The column isn't in the files any more. Spark reads it from the name of the folder. Never use a column with many values, such as an id. You would get a million folders.
=== try
## What if nobody gives a schema?
Add a cell at the end of the notebook:
```python
guess = spark.read.option("header", True).csv(csv_path)
guess.printSchema()
```
Every column is a `string`. Add `.option("inferSchema", True)`, and compare.
## Let the load stop at a bad row
```python
strict = (spark.read.schema("order_id INT, order_date DATE, amount DECIMAL(10,2)")
          .option("header", True).option("mode", "FAILFAST").csv(bad_csv))
strict.show()
```
It fails with `MALFORMED_RECORD_IN_PARSING`. Use this mode if a single bad row means that the whole file is wrong.
=== questions
## Why is Parquet faster than CSV?
It is stored by column, compressed, and has the smallest and largest values. Spark reads only what the query needs.
## You wrote to orders.csv, and it is a folder. Is that a mistake?
No. Each partition writes its own file into the folder.
## Why don't you use inferSchema in a daily load?
It costs time, and the types can change from day to day.
