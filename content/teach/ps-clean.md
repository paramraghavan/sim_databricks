=== idea
### What a DataFrame is
A **DataFrame** is a table in Python: rows, and columns with names and types. But it doesn't hold the rows. It holds the **plan** of how to get them. That is why a DataFrame of a billion rows fits into a variable.

### It never changes
Every step returns a **new** DataFrame. The old one stays as it is. So this does nothing useful:

```
orders.where("amount > 50")            # the result is thrown away
large = orders.where("amount > 50")    # this is right
```

That is why people write long chains: each line takes the result of the line before.

### Transformations and actions

| Kind | Examples | What happens |
|---|---|---|
| **Transformation** | `select`, `where`, `withColumn`, `join` | Nothing yet. Spark only adds the step to the plan |
| **Action** | `show`, `count`, `collect`, `write` | Spark runs the plan |

An error in your data, such as a bad date, therefore appears at the action, perhaps ten lines after the line that caused it. An error in the name of a column appears at once.

### Columns and functions
`F.col("amount")` means "the column amount". `F.lit(0)` means "the value 0". The functions in `F` work on whole columns: `F.lower`, `F.trim`, `F.when`. Use them, and not a Python loop. Spark runs them inside its engine, on many partitions at once.

### NULL is not a value
`NULL` means "unknown". Three things follow from that:

- `NULL = NULL` isn't true. Use `isNull()` and `isNotNull()`.
- `amount >= 50` is unknown for a missing amount, so `where` drops the row.
- `sum` and `avg` leave out `NULL`.
=== steps
## Make the orders
Do: Click **Open the notebook**, and run the first code cell.
Happens: Two small DataFrames, `orders` and `customers`. The version of Spark is printed, and the six orders.
Why: Run this cell first. The others use its variables. If you see `NameError: name 'orders' is not defined`, this cell hasn't run yet.
## Select and filter
Do: Run the next cell.
Happens: The same filter, written in two ways: with `F.col`, and as SQL text.
Why: Both do the same. The text is shorter. `F.col` is better when the condition is put together by code. With `F.col`, each part needs its own parentheses, and you write `&` and `|`, not `and` and `or`.
## Clean and derive
Do: Run the next cell.
Happens: ` PAID ` becomes `paid`, a missing status becomes `unknown`, and each order gets a band: high, standard, or missing.
Why: `F.when` is the `CASE WHEN` of SQL. The first condition that is true wins. So the test for `NULL` comes first.
## Bad values and dates
Do: Run the next cell.
Happens: `abc` becomes `NULL`, and a second query shows the row that couldn't be changed. Then the orders of March.
Why: Look at the date range: from March 1, and **before** April 1. This is right for every month, and also for times such as 23:59.
## Append by name
Do: Run the next cell.
Happens: Two DataFrames with different column orders are put together correctly.
Why: `union` goes by position. If the columns are in another order, the amounts land in the column for ids, and you get no error. `unionByName` goes by name. Always use it.
## JSON and arrays
Do: Run the next cell.
Happens: A text with a list becomes one row for each item. Order 102 has an empty list, and is still there.
Why: `explode` would lose order 102. `explode_outer` keeps it, with `NULL`.
## SQL and Python together
Do: Run the last two cells.
Happens: A DataFrame gets a name for SQL, and the result of the SQL is a DataFrame again.
Where: `guide_orders` isn't in the catalog. A temporary view lives only in the session of this notebook.
Why: You don't have to choose. Use SQL for the joins and sums, and Python for the rest.
=== code
## withColumn
Adds a column, or replaces one with the same name. `.withColumn("status", F.lower(F.trim("status")))` cleans the status and keeps the name.
## fillna and coalesce
`fillna({"status": "unknown"})` fills empty places in the columns that you name. `F.coalesce("amount", F.lit(0))` takes the first value that isn't `NULL`. Be careful with 0 for a missing amount. "Unknown" and "nothing" aren't the same, and the average changes.
## from_json with a schema
The text in quotes says which structure you expect: `STRUCT` is an object with fields, `ARRAY` is a list. A field that isn't in the schema is left out. A field that is missing in the text becomes `NULL`.
## args={"min_amount": 50}
A **parameter**: `:min_amount` in the text is filled with the value. Don't put values into the text with an f-string. A quote inside the value would break the SQL, or let somebody change its meaning.
=== try
## Where did the row with NULL go?
Add a cell at the end of the notebook:
```python
print("all:", orders.count())
print("50 or more:", orders.where("amount >= 50").count())
print("less than 50:", orders.where("amount < 50").count())
```
2 and 3 make 5, not 6. The order without an amount is in neither group. Find it with `orders.where("amount IS NULL").show()`.
## Break a union
```python
orders.select("order_id", "customer_id").union(orders.select("customer_id", "order_id")).show()
```
No error, and half of the rows are wrong. That is why you use `unionByName`.
=== questions
## What does orders.where(...) return?
A new DataFrame. `orders` itself doesn't change.
## Why does an error appear ten lines later?
Spark is lazy. It runs the plan at the first action, and only then it meets the bad value.
## What is the difference between F.lit and F.col?
`F.lit(5)` is a fixed value. `F.col("x")` is a column.
## Why shouldn't you use a Python loop over the rows?
The loop runs on one computer, row by row, and all of the data must first go there. Column functions run in the engine, on all partitions.
