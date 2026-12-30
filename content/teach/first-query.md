=== idea
### What Databricks is
Databricks is a place where a team keeps its data and works with it. You open it in the browser. The data stays in cheap cloud storage, and computers are switched on only while somebody needs them.

Three parts work together:

| Part | What it does | In this lab |
|---|---|---|
| Storage | Keeps the data as files | The folder `data` on your computer |
| Compute | Reads the files and does the calculation | One local Spark. See the page Compute |
| Catalog | Knows the name of every table, where its files are, and who may read it | The page Catalog |

Storage and compute are separate on purpose. You can keep ten years of data and pay for a computer for only ten minutes a day.

### What Spark is
Spark is the engine. It cuts a table into pieces, called **partitions**, and works on many pieces at the same time. On a real cluster the pieces are spread over many machines. Here they are spread over the cores of your computer. The code is the same.

### Notebooks and cells
A notebook is a page with cells. A cell holds code or text. When you run a cell, its result stays under it. All cells of a notebook share one **session**: a name that you define in the first cell is known in the second.

A cell uses the language of its notebook. A first line such as `%python`, `%sql`, or `%md` changes the language for that cell only.

### SQL or PySpark?
Both go to the same engine, and Spark makes the same kind of plan for both. So neither is faster. Take SQL for questions about tables. Take PySpark when you need loops, functions, or tests around the question.

### Names have three parts
`samples.nyctaxi.trips` means: catalog `samples`, schema `nyctaxi`, table `trips`. A **catalog** is the largest box, a **schema** is a box inside it, and a **table** holds rows and columns.
=== steps
## Run the SQL cell
Do: Click **Open the notebook** above. Click in the first code cell, and press Shift+Enter.
Happens: Spark reads the 6000 trips, leaves out those without a distance, makes one group for each pickup place, and counts. You see five rows.
Why: This is the basic form of most analysis: filter, group, summarize, sort. If you can read this query, you can read most reports.
## Run the PySpark cell
Do: Press Shift+Enter in the next code cell.
Happens: You see the same five places with the same counts. The numbers match because both cells ask the same question.
Why: Each line of the PySpark code is one part of the SQL query. Compare them side by side, and you already know the most used functions.
## Make a chart
Do: Under a result, click **Chart**. Choose `pickup_zip` for X, and `trips` for Y.
Happens: The page draws the five rows that it already has. It doesn't ask Spark again.
Why: A picture shows at once whether one place is far ahead. Use it to check your result before you send it to somebody.
=== code
## WHERE trip_distance > 0
A filter on single rows. It runs **before** the grouping. Some trips have the distance 0. They are probably mistakes, so they shouldn't count.

A filter on a group, such as "only places with more than 100 trips", comes after the grouping, and is written with `HAVING`.
## count(*), avg, and GROUP BY
`GROUP BY pickup_zip` puts all rows with the same place together. `count(*)` counts the rows of each group. `avg(fare_amount)` takes the average, and `round(..., 2)` keeps two decimals.

Every column in the `SELECT` must be in the `GROUP BY`, or inside a function such as `count` or `avg`. Otherwise Spark doesn't know which of the many values to show.
## The same in PySpark

| SQL | PySpark |
|---|---|
| `FROM samples.nyctaxi.trips` | `spark.table("samples.nyctaxi.trips")` |
| `WHERE` | `.where(...)` |
| `GROUP BY` | `.groupBy(...)` |
| `count(*) AS trips` | `.agg(F.count("*").alias("trips"))` |
| `ORDER BY trips DESC` | `.orderBy(F.desc("trips"))` |
| `LIMIT 5` | `.limit(5)` |

`spark` is the session, and Databricks makes it for you. `F` is the usual short name for the functions of Spark.
## display(top_pickups)
The lines before it only describe the work. Spark starts when you ask for a result, and `display` does that. This is called **lazy evaluation**. Because Spark sees all of the steps first, it can plan them better: for example, it reads only the three columns that it needs.
=== try
## Which places have an expensive average fare?
```sql
SELECT pickup_zip, count(*) AS trips, round(avg(fare_amount), 2) AS average_fare
FROM samples.nyctaxi.trips
GROUP BY pickup_zip
HAVING count(*) > 100
ORDER BY average_fare DESC;
```
`HAVING` looks at the finished groups. Write `WHERE count(*) > 100` instead, and read the error.
## Forget a column in GROUP BY
```sql
SELECT pickup_zip, dropoff_zip, count(*) AS trips
FROM samples.nyctaxi.trips
GROUP BY pickup_zip;
```
This fails with `MISSING_AGGREGATION`. You will see this error often. Add `dropoff_zip` to the `GROUP BY`, and it works.
=== questions
## Is PySpark faster than SQL?
No. Both become the same kind of plan in the same engine. The difference is how you like to write and test the code.
## What is the difference between WHERE and HAVING?
`WHERE` filters rows before they are grouped. `HAVING` filters the groups afterwards.
## Why did nothing run until display?
Spark is lazy. It collects the steps, makes a plan for all of them, and starts only when somebody needs the result.
