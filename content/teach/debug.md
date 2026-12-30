=== idea
### An error is a message to you
Red text looks bad, but it is the most helpful output that there is. Beginners often scroll past it, change something, and run again. Read it instead, in this order:

1. **The first line.** The word in square brackets, such as `[CAST_INVALID_INPUT]`, is the kind of error. You can search for it on the internet.
2. **The suggestion.** Many messages name the solution: "Did you mean ...?", or "use `try_cast`".
3. **For an error in Python: the last line.** It says what happened. The lines above say where, in which cell and which line.

### Two times when errors come

| When | Examples | Why |
|---|---|---|
| At once, before any data is read | A wrong column, a wrong table, a spelling mistake | Spark checks the plan |
| During the run | Text that isn't a number, a division by zero, no memory | Only a certain row causes it |

The second kind comes at the **action**, because Spark is lazy. The cause can be ten lines above.

### Make it smaller
When a long query fails, or gives a strange number, don't look at all of it. Cut it in half. Does the first half give what you expect? Then the mistake is in the second half. Continue until one line is left.

### Questions that find most mistakes
- How many rows went in, and how many came out?
- Which columns have missing values?
- Is a key there more than once?
- What has changed since yesterday: the code, or the data?

### Error, and what to do

| Text in the error | Probably |
|---|---|
| `UNRESOLVED_COLUMN` | A spelling mistake, or a column that you dropped before. Run `df.printSchema()` one line above |
| `AMBIGUOUS_REFERENCE` | Both tables of the join have this column |
| `CAST_INVALID_INPUT`, `DIVIDE_BY_ZERO` | One bad value. Use `try_cast` or `try_divide`, and look at the row |
| `Cannot convert column into bool` | You wrote `and` or `or`. Use `&` for and, `~` for not, and put each condition in brackets |
| `Column is not iterable` | You used `sum` or `max` of Python. Use `F.sum` |
| `DELTA_MULTIPLE_SOURCE_ROW_MATCHING_TARGET_ROW_IN_MERGE` | The new data has the same key twice. Keep the newest with `row_number()` |
| `DELTA_FAILED_TO_MERGE_FIELDS`, schema mismatch | A new column, or a new type |
| `ConcurrentAppendException` | Two jobs changed the same data. Run it again, and keep them apart |
| `TABLE_OR_VIEW_NOT_FOUND`, `PERMISSION_DENIED` | A wrong name, or a missing right. Use all three names |
| `JVM_ATTRIBUTE_NOT_SUPPORTED`, `sparkContext` | Serverless has no RDDs. Use DataFrames |

### No memory: driver or executor?
The **driver** runs your Python and plans the work. The **executors** hold the data.

- The driver is full: `collect()` or `toPandas()` on a large table, or a broadcast that is too large.
- An executor is full: skew, partitions that are too large, or a very large list in one row. "Container killed ... exceeding memory limits", or exit code 137, often means the memory **next to** Java, where Python works.

More memory is the last answer, and not the first.

### One failure makes a hundred messages
Look for the **first** failure in time, and in it for the last `Caused by:`. Did a task fail four times, on different machines? Then it is the data or the code, and starting it again doesn't help. Did it fail once, and then work? Then it was the machine, and Spark has repaired it.
=== steps
## Make four orders
Do: Click **Open the notebook**, and run the first code cell.
Happens: Four rows, one of them with missing values.
Why: The next cells fail on purpose. Before you read the text here, read the error, and say what is wrong.
## Mistake 1: a wrong column
Do: Run the next cell.
Happens: `UNRESOLVED_COLUMN.WITH_SUGGESTION`, and a list of names that exist.
Why: There is no `order_total`. This error comes at once, because Spark knows the columns before it reads any row.
## Mistake 2: text that isn't a number
Do: Run the next cell.
Happens: `CAST_INVALID_INPUT`. The message names `try_cast`.
Why: Older versions of Spark gave `NULL` here without a word. Now Spark stops, because a quiet mistake is worse than a loud one.
## Mistake 3: two columns with the same name
Do: Run the next cell.
Happens: `AMBIGUOUS_REFERENCE`.
Why: Both tables have a `customer_id`, and the join kept both. Spark doesn't guess.
## Mistake 4: an error in your own function
Do: Run the next cell.
Happens: `ZeroDivisionError: float division by zero`, and the line `return 100 / (amount - 40)`.
Why: One order has the amount 40. The code is right for all of the other rows. Think about such edge cases, or let a test do it.
## The repairs
Do: Run the next cell. Compare each line with the mistake that it repairs.
Happens: Three tables, and no error.
Why: The right column name, `try_cast`, and a join with the name of the column as text, which keeps it only once.
## Three quick looks
Do: Run the last cell.
Happens: The columns with their types, the missing values in each column, and the customers who are there more than once.
Why: Do these three things with every table that is new to you. It takes one minute.
=== code
## F.sum(F.col(c).isNull().cast("int"))
`isNull()` gives true or false. As a number, that is 1 or 0. The sum is the number of missing values. The `for` around it does this for each column.
## orders.join(customers, "customer_id")
When you give the name as text, the result has the column once. That avoids mistake 3.
=== try
## Repair mistake 4
Add a cell at the end of the notebook:
```python
@F.udf("double")
def price_each(amount):
    if amount == 40:
        return None
    return 100 / (amount - 40)

orders.where("amount IS NOT NULL").select("amount", price_each("amount").alias("price")).show()
```
Then think about it: is `None` right here, or does the order with 40 show a mistake in the data?
## Find the row that is guilty
```python
raw = spark.createDataFrame([("10",), ("2O",), ("30",)], "amount STRING")
raw.where("amount IS NOT NULL AND try_cast(amount AS INT) IS NULL").show()
```
Somebody has written the letter O, and not a zero. With this query you find the bad row among millions.
=== questions
## Where do you look first in an error of Spark?
At the first line, with the word in square brackets.
## And in an error of Python?
At the last line. It says what happened.
## Your code worked yesterday, and fails today. The code is the same. What do you check?
The data. Probably a new value, a missing value, or a new column.
## A job always fails at the write. Is the write the problem?
Often not. Because Spark is lazy, all the steps before it run at that moment.
