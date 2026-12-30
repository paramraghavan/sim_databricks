=== idea
### What happens when you press Run

```
your code  ->  plan  ->  jobs  ->  stages  ->  tasks
```

- Spark makes a **plan** from your code, and improves it. For example, it moves filters as far forward as it can.
- An action starts a **job**.
- A job is cut into **stages**. A new stage begins where data must move.
- A stage has many **tasks**. One task works on one partition, on one core.

A stage is finished when its **last** task is finished. Remember this sentence. It explains most slow queries.

### The shuffle
To join or group, all rows with the same key must be on the same machine. So every machine sends rows to every other machine. This is the **shuffle**. In the plan it is called `Exchange`. Network and disk are slow, so fewer and smaller shuffles are the main way to a faster query.

### Two ways to join

| Join | How it works | Good for |
|---|---|---|
| **SortMergeJoin** | Shuffle both tables by the key, sort them, and put them together | Two large tables |
| **BroadcastHashJoin** | Send the whole small table to every machine. The large table doesn't move | A large table and a small one |

Spark chooses the broadcast join by itself if it knows that one side is small. By default the limit is 10 MB. If it doesn't know the size, you can help with `F.broadcast(...)`. If you broadcast a table that is too large, the memory is full, and the query fails.

### Skew
**Skew** means that one key has far more rows than the others: one large customer, or the value `NULL`. All of its rows go into the same partition. So 199 tasks are finished after 5 seconds, and one works for 20 minutes. More machines don't help, because this one task can't be split like that.
=== steps
## Compare two joins
Do: Click **Open the notebook**, and run the first two code cells.
Happens: Two plans. In the first one you find `SortMergeJoin`, and `Exchange` on both sides. In the second one you find `BroadcastHashJoin`, and the large table has no `Exchange` before the join.
Why: Both give the same result. The `assert` at the end checks it. Only the way is different.
## Read the plan from the bottom to the top
Do: Look at the tree at the beginning of each plan. Begin at the lowest line, and follow it up.
Happens: At the bottom is the reading of the data, then the filter, then the join, and at the top the final result.
Why: You don't have to understand every line. Look for three things: `Exchange`, the kind of join, and whether filters are far down.
## Find a hot key
Do: Run the last cell.
Happens: Customer 1 has 90 of the 100 rows. Of the partitions, one has nearly all of the rows.
Why: Do this count on the join key before you blame the cluster. It takes one line.
## Look at the Spark UI
Do: Click **Compute**, and open the Spark UI. Click **SQL / DataFrame**, and then the newest query with the name `Broadcast lab`.
Happens: The plan as a picture, with the number of rows in each box.
Why: The plan says what Spark wanted to do. The Spark UI says what really happened, and how long it took. In real Databricks, the query profile shows the same.
=== code
## explain("formatted")
Shows the plan, without running the query. In SQL you write `EXPLAIN FORMATTED` before the query.
## .hint("merge") and F.broadcast(...)
Both are wishes to Spark. The first one is only here so that you see the slow way. In your own code, use `F.broadcast` if you are sure that the table is small and stays small.
## spark_partition_id()
The number of the partition in which a row is. Group by it, and you see how evenly the rows are spread.
## AdaptiveSparkPlan
The first line of the plan. Spark can change the plan while it runs, when it sees the real sizes. This is called AQE, for adaptive query execution. It can change a join to a broadcast join, join small partitions, and split a very large one. So many problems that you read about in old articles are now solved without you.
=== try
## Does the filter come first?
Add a cell at the end of the notebook:
```python
lab_orders.join(lab_customers, "customer_id").where("region_id = 3").explain()
```
You wrote the filter after the join. Look for `Filter` in the plan: Spark has moved it below the join. So write your code so that people can read it. The engine puts the steps into a good order.
## How many partitions?
```python
print(lab_orders.rdd.getNumPartitions())
print(spark.conf.get("spark.sql.shuffle.partitions"))
```
The first number is how many tasks read the data. The second is how many partitions a shuffle makes. Here it is 4, because the data is small. On a normal Spark it is 200, and Databricks can also choose it by itself.
## Read only one month
```python
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.plan_lab")
sales = spark.range(1000).select(
    "id", F.date_add(F.lit("2026-01-01"), (F.col("id") % 90).cast("int")).alias("day"),
    (F.col("id") % 50).alias("amount"))
(sales.withColumn("month", F.date_format("day", "yyyy-MM"))
    .write.mode("overwrite").partitionBy("month").saveAsTable("workspace.plan_lab.sales"))

one_month = spark.table("workspace.plan_lab.sales").where("month = '2026-02'")
print("Rows:", one_month.count())
one_month.explain()
```
Find `PartitionFilters` in the plan. Spark opens only the folder of February. If it is empty in one of your own queries, Spark reads everything.
## Keep a result in memory
```python
busy = spark.table("workspace.plan_lab.sales").where("amount > 25").cache()
print("First count, fills the cache: ", busy.count())
print("Second count, reads the cache:", busy.count())
busy.explain()
busy.unpersist()
```
`InMemoryTableScan` in the plan means that Spark takes the rows from the cache. Cache only what you use more than once, and give the memory back with `unpersist`. Run the cell before this one first, because it makes the table.
=== questions
## What does Exchange mean in a plan?
A shuffle: rows move between the machines.
## When does a broadcast join help?
When one side is small enough to fit into the memory of every machine.
## 199 of 200 tasks are finished, and the last one runs for a long time. What do you suspect?
Skew. One key has far more rows than the others.
## Would more machines help against skew?
Not much. One task waits for one key. Look at the key first.
