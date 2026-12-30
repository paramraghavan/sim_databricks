=== idea
### When a built-in function isn't enough
Spark has several hundred functions. Sometimes you still need your own rule: a special check digit, or a Python library. Then you write a **UDF**, a user-defined function. But it has a price, so first look at the choices:

| Way | How the data travels | Speed |
|---|---|---|
| Built-in function, such as `F.lower` | It stays in the engine | Fastest |
| **pandas UDF** | Goes to Python in blocks of many rows | Good |
| **Python UDF** | Goes to Python and is handled row by row | Slowest |

### Why is a Python UDF slow?
Spark's engine runs in Java. Your function is Python. So the values must be packed, sent to a Python program, unpacked, calculated, and all the way back. This often costs more than the calculation itself.

There is a second price. Spark can't look into your function. It doesn't know that `size_name(amount) = 'large'` means `amount >= 100`. So it can't skip any files, and it must calculate every row.

### Three questions before you write one
1. Is there a built-in function? Look in the list for text, dates, and arrays.
2. Can I write it with `F.when`, or as an expression in SQL?
3. Do I really need a Python library? Then take a pandas UDF.

### NULL arrives as None
In a Python UDF, a missing value arrives as `None`. `None >= 100` is an error in Python, and one such row stops the whole query. So the first line of nearly every Python UDF asks for `None`.

### One table for each group
Sometimes the rule needs all rows of a customer at once, for example a forecast. `applyInPandas` gives your function one pandas table for each group. All rows of one group must fit into the memory of one worker.
=== steps
## Make four orders
Do: Click **Open the notebook**, and run the first code cell.
Happens: Four rows. One status has spaces, and order 104 has no status and no amount.
Why: The row with the missing values is the most important one. Every function has to handle it.
## Way 1: a built-in function
Do: Run the next cell.
Happens: The status is clean, and the missing one is `unknown`.
Why: Three functions, one inside the other. Read them from the inside to the outside: `trim`, then `lower`, then `coalesce`.
## Way 2: a pandas UDF
Do: Run the next cell.
Happens: 129.6 for order 101, and `NULL` for order 104.
Why: `amount` isn't one number here. It is a whole **Series**, a column in pandas. `amount * 1.08` calculates all of them at once, and handles missing values by itself.
## Way 3: a Python UDF
Do: Run the next cell.
Happens: `large`, `small`, `small`, and `no amount`.
Why: Here `amount` is a single number, and the function runs once for each row. Try to write the same with `F.when`. It is as short, and much faster.
## One pandas table for each customer
Do: Run the last cell.
Happens: The largest order of customer 1 and of customer 2.
Why: For this small question, a window function would be better. But the same form works for things that SQL can't do.
=== code
## @F.pandas_udf("double")
The type in quotes is the type of the **result**. Spark must know it before it runs anything. If your function returns something else, you get an error, or `NULL`.
## if amount is None
Remove this line, and run the cell again. You get a `TypeError` for order 104.
## applyInPandas(top_order, "customer_id INT, ...")
Again you have to say which columns come back. The function gets a pandas table, and must return a pandas table with exactly these columns.
=== try
## The same rule without a UDF
Add a cell at the end of the notebook:
```python
display(orders.select("order_id",
    F.when(F.col("amount").isNull(), "no amount")
     .when(F.col("amount") >= 100, "large")
     .otherwise("small").alias("size")))
```
The same result, and everything stays in the engine.
## See the difference in the plan
```python
orders.select(size_name("amount")).explain()
```
Find `BatchEvalPython`. This is the trip to Python. The version with `F.when` doesn't have it.
=== questions
## Why is a Python UDF slow?
Each row travels to Python and back, and Spark can't look into the function.
## Pandas UDF or Python UDF?
Pandas UDF. It gets many rows at once. Take a Python UDF only for small data.
## What must a Python UDF always handle?
`None`, for missing values.
