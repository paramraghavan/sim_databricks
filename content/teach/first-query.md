=== known
You know Python, PySpark, or SQL. In this lesson you use them in Databricks for the first time.
=== idea
### Your code stays the same. What is around it changes.
![Five things that you know, and what takes their place in Databricks](/static/img/l-first-query.svg)

Databricks runs Spark, so your SQL and your PySpark work as you know them. These 14 lessons show you the right side, step by step, with one small project: the daily orders of a shop.

### A notebook
A page with cells. It has one language, here SQL. A first line such as `%python` changes the language of one cell.
=== steps
## Run the SQL cell
Do: Click **Open the notebook** above. Click in the first code cell, and press Shift+Enter.
Happens: Five rows: the pickup places with the most taxi trips.
Where: The notebook is on the page **Workspace** now. That page holds your code.
Why: It is SQL as you know it. Only the name of the table is new: `samples.nyctaxi.trips` has three parts.
## Run the PySpark cell
Do: Press Shift+Enter in the next code cell.
Happens: The same five places, with the same numbers.
Why: You didn't create a session, because Databricks has done it. Both cells go to the same engine, so neither language is faster. Take the one that fits the task.
## Make a chart
Do: Under a result, click **Chart**. Choose `pickup_zip` for X, and `trips` for Y.
Happens: The page draws the five rows that it already has.
Why: `display` can do this, and `show` can't. It is the quickest way to check a result.
=== more
## What Databricks is
Databricks is a place where a team keeps its data and works with it. You open it in the browser. The data stays in cheap cloud storage, and computers are switched on only while somebody needs them.

Three parts work together:

| Part | What it does | In this lab |
|---|---|---|
| Storage | Keeps the data as files | The folder `data` on your computer |
| Compute | Reads the files and does the calculation | One local Spark. See the page Compute |
| Catalog | Knows the name of every table, where its files are, and who may read it | The page Catalog |

Storage and compute are separate on purpose. You can keep ten years of data and pay for a computer for only ten minutes a day.
## SQL or PySpark?
Both go to the same engine, and Spark makes the same kind of plan for both. So neither is faster. Take SQL for questions about tables. Take PySpark when you need loops, functions, or tests around the question.
=== code
## %python
This notebook expects SQL. The first line `%python` says that this cell is Python. `%md` makes a cell with text, and `%run` starts another notebook.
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
Spark is lazy, as always: the lines before only describe the work, and `display` starts it. `collect` and `count` start it, too.
=== try
## Use the result of one cell in the next one
Click **+ Code** at the end, and run this:
```python
%python
top_pickups.where("trips > 100").count()
```
The variable `top_pickups` is still known, because both cells belong to one session.
## Which places have an expensive average fare?
```sql
SELECT pickup_zip, count(*) AS trips, round(avg(fare_amount), 2) AS average_fare
FROM samples.nyctaxi.trips
GROUP BY pickup_zip
HAVING count(*) > 100
ORDER BY average_fare DESC;
```
`HAVING` looks at the finished groups. Write `WHERE count(*) > 100` instead, and read the error.
=== questions
## Do you create a SparkSession in Databricks?
No. `spark` is ready in every notebook.
## Is PySpark faster than SQL?
No. Both become the same kind of plan in the same engine. The difference is how you like to write and test the code.
## Where is the notebook, and where is the table?
The notebook is on the page **Workspace**. The table is on the page **Catalog**. Lesson 2 shows both.
