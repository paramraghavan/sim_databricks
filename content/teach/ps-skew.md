=== idea
### Look before you run
Most slow jobs show a sign before they start. Look at five things:

| Look at | Stop, and repair it, if |
|---|---|
| 1. The files | There are thousands of tiny files, or one large `.gz` file, which Spark can't split |
| 2. The keys of the join | Many are `NULL`, or one key has a large share of the rows |
| 3. The size of the result | It has more rows than you expect |
| 4. The plan | It reads the whole table, or joins without `=` |
| 5. One day of data | The result is wrong, or one day already takes long |

You can calculate the size of a join without running it. For each key: the rows on the left **times** the rows on the right. 1,000 and 500 rows with the same key make 500,000.

### Six ways to repair a skewed join
Begin at the top, and stop when it is fast enough:

1. Remove the duplicates in the small table. They are a mistake in the data, and not only slow.
2. **Broadcast** the small table. Without a shuffle, there is no skew.
3. Let Spark do it. Adaptive execution (AQE) splits very large partitions of a join by itself.
4. Take out the rows with the key `NULL`, and add them again after the join. They can't match.
5. Join the few **hot keys** by themselves.
6. Add a **salt**: a random number on the large side, and each number once on the small side. So one key is spread over many tasks. Use it last, because it makes the code harder to read.

### repartition or coalesce?

| Question | `repartition(n)` | `coalesce(n)` |
|---|---|---|
| Does it shuffle? | Yes | No, it puts neighbors together |
| Can it make more partitions? | Yes | No |
| Are the parts equal? | About equal | Often not |

Not sure? Use neither. For exactly one file at the end, take `repartition(1)`. With `coalesce(1)`, the steps before it also run in one task.

### cache, checkpoint, or a table?

| Way | Use it when |
|---|---|
| `cache()` | You use a slow result several times in one job. Not on serverless |
| `localCheckpoint()` | The plan gets too long, for example in a loop |
| Save a table | Others need it too, you want to look at it later, or you are on serverless |

If you use a result once, do none of these.

### A rule of thumb for sizes
A good partition has about 128 MB. So the number of shuffle partitions is about the GB of the shuffle × 8: 300 GB make 2,400. If 80 tasks run at once, that is 30 rounds. First let Spark choose, and measure.

### What do you see in the Spark UI?

| What you see | Probably |
|---|---|
| One task runs much longer than the others | Skew |
| One task in the whole stage | One file that can't be split, `coalesce(1)`, or a window without `partitionBy` |
| All tasks are slow, and there is **spill** | The parts are too large for the memory. Use more shuffle partitions |
| Thousands of tiny tasks | Too many small files |
| A long gap between two jobs | The driver works alone: a Python loop, or `toPandas()` |
| Many more rows come out of a join than go in | The same key is there more than once on both sides |
=== steps
## Make data with typical mistakes
Do: Click **Open the notebook**, and run the first code cell.
Happens: The two tables are only planned, so it is fast. Of the 200,000 orders, 30 % belong to customer 1, and 5 % have no customer. In the customer table, customer 1 is there twice.
Why: Real data has exactly these three mistakes.
## Look at the keys before the join
Do: Run the next cell.
Happens: Customer 1 has 60,000 orders, and the next one has only a few. 10,000 orders have no customer. The last line says: the left join will return 260,000 rows.
Why: 200,000 orders can't become 260,000. Customer 1 is counted twice. The job wouldn't fail. The totals would be wrong.
## See the skew
Do: Run the next cell. It switches off the help of Spark, so that you can see the problem.
Happens: The largest part has about 76,000 rows, and the smallest about 15,000.
Why: One part is one task. The stage is finished when the largest one is finished.
## Repair it: take out the NULLs and the hot key
Do: Run the next cell.
Happens: The parts are nearly equal now, and the number of rows is still 200,000.
Why: Rows without a key skip the join. Customer 1 gets a join of its own, with a small table that Spark can broadcast.
## Repair it with a salt
Do: Run the last cell.
Happens: The largest part is much smaller than at the beginning. The totals of both ways are the same.
Why: Always compare the result with the slow way. A fast join with a wrong result is worse than a slow one.
=== code
## spark.conf.set(...)
Changes a setting for this session. Here it switches off broadcast and adaptive execution. **Don't do this in real work.** The last cell sets them back.
## F.explode(F.sequence(F.lit(0), F.lit(SALT - 1)))
Makes each customer 8 times, once for each salt from 0 to 7. So each order finds its customer, with any salt.
## unionByName(..., allowMissingColumns=True)
Puts the rows without a customer back. The columns that they don't have become `NULL`.
=== try
## What does Spark do by itself?
Run the last cell of the notebook first. Then add a cell:
```python
lookup = customers.dropDuplicates(["customer_id"])
orders.join(lookup, "customer_id", "left").explain()
```
You see `BroadcastHashJoin`: the customer table is small, so Spark avoids the shuffle and the skew. Most of the time, you have nothing to do.
## repartition and coalesce
```python
df = spark.range(1000).repartition(8)
print("coalesce(20):   ", df.coalesce(20).rdd.getNumPartitions())
print("repartition(20):", df.repartition(20).rdd.getNumPartitions())
print("coalesce(2):    ", df.coalesce(2).rdd.getNumPartitions())
```
`coalesce` can't make more parts than there are.
## Don't take random samples of both tables
```python
a = orders.sample(0.01, seed=1); b = lookup.sample(0.01, seed=2)
print("Random samples find a partner:", a.join(b, "customer_id").count(), "of", a.count())
keep = F.pmod(F.xxhash64("customer_id"), F.lit(100)) == 7
print("The same customers on both sides:", orders.where(keep).join(lookup.where(keep), "customer_id").count(), "of", orders.where(keep).count())
```
Choose the sample by the key. And remember that the hot key may not be in it.
=== questions
## 199 tasks take 10 seconds, and one takes 40 minutes. What is it?
Skew. Count the rows for each key. It is often `NULL`, or a default value such as 0.
## A key has 1,000 rows on the left and 500 on the right. How many rows does the join make?
500,000.
## A stage has 10 tasks, and the cluster has 400 cores. Does a larger cluster help?
No. 10 tasks use 10 cores. Find out why there are only 10.
## Why does a salt need both sides?
A salt only on the left finds no partner on the right.
## Your test with 1 % of the data was fast, and the full job hangs. What did the test not show?
Skew. The largest key wasn't in the sample, or it was small there.
