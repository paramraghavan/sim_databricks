=== idea
### A driver and its workers
When you run Spark, two kinds of programs work together:

| Part | Its work | In the picture |
|---|---|---|
| **Driver** | Reads your code, makes the plan, and gives out the work | The manager of a kitchen |
| **Executors** | Do the work, each on its own part of the data | The cooks |

On a real cluster, the executors are on many machines. In this lab, everything is on your computer, in one program. The code is the same.

### Partitions
Spark cuts the data into **partitions**. One **task** works on one partition, on one core. If you have 8 partitions and 4 cores, 4 tasks run at the same time, and the other 4 wait. So the number of partitions decides how much can happen at once.

### Lazy on purpose
Spark doesn't do anything when you write `groupBy`. It only notes the step. It begins when you ask for a result.

| Transformations (nothing happens) | Actions (the work begins) |
|---|---|
| `select`, `where`, `withColumn` | `show`, `display` |
| `join`, `groupBy`, `orderBy` | `count`, `collect` |
| | `write`, `saveAsTable` |

Why is that good? A cook who hears the whole order first works better than one who begins after the first word. Spark sees all of the steps, and leaves out what isn't needed: it reads 3 of 50 columns, or puts the filter first.

### It has a price
If you use the same DataFrame in two actions, Spark normally does the work **twice**. It doesn't promise to keep the first result. If the work is expensive, save the result as a table, or keep it in memory with `cache()`.

### Be careful with collect
`collect()` and `toPandas()` bring **all** rows to the driver, into the memory of one machine. With ten rows that is fine. With a hundred million, the driver stops. Use `show`, `limit`, or `write` instead.

### Compute on Databricks
In a real workspace you first choose who does the work:

| Compute | Good for |
|---|---|
| Serverless | Most notebooks and jobs. It starts in seconds |
| SQL warehouse | SQL and dashboards |
| Classic cluster | Special machines or libraries |

You pay for the time that it runs. That is why compute should stop by itself when nobody uses it.

### The optimizer reads your whole query
Before Spark runs your code, the **optimizer** (Catalyst) improves the plan. It moves filters down to the files, leaves out columns that nobody needs, and chooses the kind of join. While the query runs, **adaptive execution** (AQE) looks at the real sizes, and changes the plan again. On Databricks, **Photon** then runs many steps in a faster engine.

### Narrow and wide

| Kind | Examples | What it costs |
|---|---|---|
| **Narrow** | `select`, `where`, `withColumn` | Each partition works alone. Cheap |
| **Wide** | `groupBy`, `join`, `distinct`, `orderBy`, windows | Rows with the same key must meet, so data moves over the network: a **shuffle** |

### Four settings that you will meet

| Setting | What it does |
|---|---|
| `spark.sql.shuffle.partitions` | The number of partitions after a shuffle. 200, if nobody changes it |
| `spark.sql.files.maxPartitionBytes` | How much of a file one task reads: 128 MB |
| `spark.sql.autoBroadcastJoinThreshold` | Up to which size Spark broadcasts a table by itself: 10 MB |
| `spark.sql.ansi.enabled` | Strict mode. A bad cast is an error, and not a silent `NULL` |

On serverless, Databricks chooses most of them for you.
=== steps
## Look at the engine
Do: Click **Compute** in the menu.
Happens: You see one local Spark, with its version, its memory, and its folder.
Why: In Databricks you would choose or start your compute on this page. Here there is only one, and it costs nothing.
## Make a plan
Do: Come back, click **Open the notebook**, and run the first code cell.
Happens: The text `Nothing was calculated yet` appears at once, although it is about 5 million rows.
Why: `range` and `groupBy` are transformations. The variable `digits` holds a plan, and no numbers.
## Ask for the result
Do: Run the next cell.
Happens: Ten rows, with 500000 in each. This takes a little longer.
Why: `display` is an action. Only now Spark makes the numbers, cuts them into partitions, and counts.
## Read the plan
Do: Run the next cell. Read the output from the bottom to the top.
Happens: At the bottom is `Range`, which makes the numbers. Then a first `HashAggregate`, then `Exchange`, and then a second `HashAggregate`.
Why: Each task first counts its own rows. Then the small results are brought together: `Exchange` is this move, the **shuffle**. Then they are added up. So only ten small numbers for each task travel, and not 5 million rows.
## Count the partitions
Do: Run the last cell.
Happens: The number of partitions, and how many rows are in each one.
Why: The rows are spread evenly, so all tasks take about the same time. That is what you want.
## See the work in the Spark UI
Do: Click **Compute**, and open the Spark UI. Click **Jobs**, and then the newest one.
Happens: You see the job, its stages, and its tasks.
Why: When something is slow, this is the page that shows which part took the time.
=== code
## spark.range(5_000_000)
Makes a DataFrame with one column `id`, from 0 to 4999999. It is useful for tests, because you need no file. In Python, the `_` only makes the number easier to read.
## (numbers.id % 10).alias("digit")
The rest after a division by 10: the last digit. `alias` gives the new column a name.
## digits.explain()
Shows the plan, and doesn't run it. For more details, use `explain("formatted")`.
=== try
## Is the work done twice?
Add a cell at the end of the notebook. It counts how many rows a function really sees:
```python
from pyspark.sql import functions as F
seen = spark.sparkContext.accumulator(0)

@F.udf("long")
def look(x):
    seen.add(1)
    return x

looked = spark.range(1000).select(look("id").alias("id"))
looked.write.format("noop").mode("overwrite").save()      # does the work, and saves nothing
print("After the first action: ", seen.value)
looked.write.format("noop").mode("overwrite").save()
print("After the second action:", seen.value)
```
1000, and then 2000. Spark has done all of the work again. Now add `.cache()` at the end of the line with `looked =`, and run it once more: the second number stays at 1000.
## Which columns are read?
```python
spark.table("samples.nyctaxi.trips").select("pickup_zip").explain()
```
Look for `ReadSchema` in the plan. It has only `pickup_zip`, although the table has more columns. That is the good side of being lazy.
=== questions
## What is the difference between a transformation and an action?
A transformation adds a step to the plan. An action runs the plan.
## Why is collect() dangerous?
It brings all rows into the memory of the driver, which is one machine.
## What is a partition?
A part of the data. One task works on one partition.
## You call count() and then write(). How often does Spark do the work?
Twice, unless you saved or cached the result in between.
