=== idea
### Two languages, one plan
`spark.sql("SELECT ...")` and `orders.where(...)` become the same plan, and the same engine runs it. So neither is faster. The **optimizer** (its name is Catalyst) improves both: it moves filters down to the files, and reads only the columns that you need.

| Better in SQL | Better in Python |
|---|---|
| Joins and reports that others read | The same step for many columns or tables |
| Code that analysts change | Functions with tests |
| `MERGE`, `GRANT`, `OPTIMIZE` | Calling a web service, or a Python library |

You can change the language in the middle of the work, and most teams do.

### From SQL to PySpark

| SQL | PySpark |
|---|---|
| `SELECT a, b AS c` | `df.select("a", F.col("b").alias("c"))` |
| `WHERE a = 1 AND b IS NULL` | `df.where((F.col("a") == 1) & F.col("b").isNull())` |
| `CASE WHEN ... ELSE ... END` | `F.when(...).otherwise(...)` |
| `GROUP BY k HAVING sum(x) > 10` | `df.groupBy("k").agg(F.sum("x").alias("t")).where("t > 10")` |
| `count(DISTINCT k)` | `F.countDistinct("k")` |
| `UNION ALL` | `a.unionByName(b)` |
| `WHERE EXISTS (...)` | `a.join(b, "id", "left_semi")` |
| `WHERE NOT EXISTS (...)` | `a.join(b, "id", "left_anti")` |
| `WITH paid AS (...)` | A Python variable: `paid = df.where(...)` |
| `QUALIFY rn = 1` | A window column, and then `.where("rn = 1")` |

### Three kinds of views

| View | Who sees it |
|---|---|
| `createOrReplaceTempView("x")` | Only this notebook, until the session ends |
| `createOrReplaceGlobalTempView("x")` | Every session on the same cluster. Not on serverless |
| `CREATE VIEW catalog.schema.x` | Everybody with the right to read it |

### Values never go into the text
If you put a value into the SQL text with an f-string, somebody can change your query. This is called **SQL injection**. Use `:name` in the text, and give the value in `args`. Then a value stays a value.

### If you come from another database

| You may expect | On Databricks |
|---|---|
| `7/2` is 3 | It is 3.5. Use `7 div 2` for whole numbers |
| `'Ana' = 'ana'` is true | It is false. Compare `lower(a)` with `lower(b)` |
| `"name"` is a column | It is a text. A column with a strange name gets backticks |
| `ORDER BY` puts `NULL` last | It puts `NULL` first. Add `NULLS LAST` |
| `UPDATE ... FROM` another table | Use `MERGE INTO` |
| Indexes | There are none. Use `CLUSTER BY`, so that queries skip files |

From Snowflake: a stage is a volume, a credit is a DBU, a dynamic table is a materialized view, and a role is a group.
=== steps
## Make the data, and give it a name for SQL
Do: Click **Open the notebook**, and run the first code cell.
Happens: Six orders and three customers, and two temporary views.
Where: Nowhere in the catalog. A temporary view lives only in this notebook.
Why: SQL can't see Python variables. The view gives the DataFrame a name that SQL knows. No rows are copied.
## The same question in both languages
Do: Run the next cell.
Happens: The same table twice, and then `Same result: True`.
Why: Read both slowly, line by line. This is the fastest way to learn the second language, if you know the first.
## Values, the wrong way and the right way
Do: Run the next cell. The "user" types `x' OR '1'='1`.
Happens: The glued text returns all 6 orders. With `args`, it returns 0.
Why: In the first query, the typed text became a part of the SQL. In the second one it is only a strange status that no order has.
## A list inside a row
Do: Run the next cell.
Happens: Each order with its number of items and its total quantity, still one row for each order.
Why: `explode` makes one row for each item, and then totals are easy to count twice. Functions such as `aggregate` work inside the list.
## Three ways to rank
Do: Run the last cell.
Happens: Ben and Cho both have 80 points. `row_number` gives 2 and 3, `rank` gives 2 and 2, and `dense_rank` too. Dev is 4, 4, and 3.
Why: One row for each key: `row_number`. A real competition: `rank`. The three highest prices, however many products have them: `dense_rank`.
=== code
## spark.sql(text, args={...})
`:status` in the text is a place for a value. `args` fills it.
## IDENTIFIER(:table)
A table name can't be a normal value. `IDENTIFIER` makes a name from a text. Compare the text with a list of allowed names first.
## F.aggregate("items", F.lit(0), lambda total, x: total + x["qty"])
Begins with 0, and goes through the list. For each item, it adds the quantity to the total.
## Window.orderBy(F.desc("points"))
The order in which the rows are numbered. Without `partitionBy`, all rows are in one group, and so in one task. That is fine for four rows, and slow for a billion.
=== try
## Prove that the plans are the same
Add a cell at the end of the notebook:
```python
a = spark.sql("SELECT customer_id, sum(amount) AS total FROM v_orders WHERE amount > 50 GROUP BY customer_id")
b = orders.where("amount > 50").groupBy("customer_id").agg(F.sum("amount").alias("total"))
a.explain()
b.explain()
```
Compare the two trees. Only the numbers behind the `#` differ.
## NOT IN and a missing value
```python
print("NOT IN:   ", spark.sql("SELECT * FROM v_customers WHERE customer_id NOT IN (SELECT customer_id FROM v_orders)").count())
print("left_anti:", customers.join(orders, "customer_id", "left_anti").count())
```
One order has no customer. This single `NULL` makes `NOT IN` return nothing, without an error. `left_anti` finds the one customer without an order.
## Surprises for people who know another database
```python
spark.sql("SELECT 7/2 AS a, 7 div 2 AS b, 'Ana' = 'ana' AS c, 'a' || NULL AS d, concat_ws('', 'a', NULL) AS e").show()
```
One `NULL` empties the whole text in `d`. `concat_ws` skips it.
=== questions
## Is SQL faster than PySpark?
No. Both become the same plan.
## Does createOrReplaceTempView copy the data?
No. It only gives the DataFrame a name for SQL.
## Why must you not build SQL with an f-string?
A value can change the query. Use `:name` and `args`.
## You want the newest order of each customer. row_number, rank, or dense_rank?
`row_number`. It gives exactly one row number 1 for each customer.
## Why does WHERE row_number() ... = 1 not work?
`WHERE` runs before the window functions. Number the rows in a subquery, and filter outside. On Databricks, `QUALIFY` does it in one step.
