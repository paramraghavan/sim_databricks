=== idea
### What a join does
A join puts two tables together by a key. The question is always: what happens to rows without a partner?

| Join | Keeps | Columns |
|---|---|---|
| `inner` | Only rows with a partner on both sides | Both |
| `left` | All rows of the left side. `NULL` where there is no partner | Both |
| `full` | All rows of both sides | Both |
| `left_semi` | Rows of the left side that **have** a partner | Left only |
| `left_anti` | Rows of the left side that **have no** partner | Left only |

`left_anti` is the best friend of everybody who checks data: "Which orders have a customer that we don't know?"

### The grain, again
Before a join, say what one row is on each side. Orders: one row is one order. Customers: one row is one customer. Then each order finds at most one customer, and the number of rows stays the same.

If a customer is there twice, each of their orders appears twice, and the sales are too high. There is no error. So check: **count the rows before and after the join.** After a `left` join with a clean lookup table, both numbers are equal.

### Group, or window?
`groupBy` makes one row out of many. A **window** lets each row see its group, and keeps all of the rows. Take a window for "the newest row for each order", for a running total, or for "compared with the month before".

### What moves behind the scenes
For a join or a `groupBy`, all rows with the same key must be in the same place. So Spark sends rows from one machine to another. This is a **shuffle**, and often the slowest part. The lesson **Read a plan: broadcast and skew** shows you how to see it.

### You only want to filter?
You want the customers who have an order, and no column from the orders. A normal join returns a customer with two orders twice. `left_semi` returns each customer once. `left_anti` returns those without an order. Neither one ever adds rows.

### Which way to remove duplicates?

| Your situation | Use |
|---|---|
| The whole row is there twice | `distinct()` |
| The same key, and any row will do | `dropDuplicates(["order_id"])` |
| The same key, and the newest must stay | `row_number()`, and keep number 1 |
| They are already in the table | `MERGE` on the key, so that a second load can't add them |
=== steps
## Make the orders
Do: Click **Open the notebook**, and run the first code cell.
Happens: Six orders and four customers. Two orders have a problem: 105 belongs to customer 99, who doesn't exist, and 106 has no customer at all.
Why: These two rows show the difference between the joins.
## Try the join types
Do: Run the next cell.
Happens: `inner` has 4 rows, and `left` has 6. The last list has 105 and 106.
Why: With `inner`, two orders disappear. With a real table, nobody would notice. A `NULL` key never finds a partner, not even another `NULL`.
## Alias, and check the grain
Do: Run the next cell.
Happens: The number of rows is 6 before and 6 after. The `assert` finds no duplicate customers, so nothing is printed about it.
Why: Both tables have a column `customer_id`. The aliases `o` and `c` say which one you mean. Without them you get the error `AMBIGUOUS_REFERENCE`.
## Group and pivot
Do: Run the next cell.
Happens: The totals for each month: April has 3 orders, but only 2 known amounts. Then a table with one column for each status.
Why: `count("*")` counts rows. `count("amount")` counts only the values that aren't `NULL`. If the two are different, something is missing.
## The newest row, and a running total
Do: Run the next cell.
Happens: Order 101 has two rows, and the one with 135 is kept. Then each customer gets a running total.
Why: This is the pattern from lesson 3, in Python.
## Duplicates
Do: Run the last cell.
Happens: 7 rows before, and 6 after `distinct`.
Why: `distinct` removes only rows that are equal in every column. For two versions of the same order you need the window.
=== code
## join(customers, "customer_id", "left")
With the name of the column as text, the result has this column once. With a condition, such as `F.col("o.customer_id") == F.col("c.customer_id")`, it has it twice, and you need the aliases.
## Window.partitionBy("order_id").orderBy(...)
This line only describes the window. It is used by `F.row_number().over(latest_order)`. `partitionBy` says which rows belong together, and `orderBy` which one comes first.
## .pivot("status", ["paid", "pending", "refund"])
Makes one column for each value. If you give the list, Spark doesn't have to look for the values first, and the result has the same columns every day, even if no order has a refund today.
## rowsBetween(unboundedPreceding, currentRow)
From the first row of the group up to this one. If you leave it out, rows with the same date get the same total.
=== try
## Make a join that repeats rows
Add a cell at the end of the notebook:
```python
double = customers.unionByName(customers.where("customer_id = 1"))
joined = orders.join(double, "customer_id", "left")
print("before:", orders.count(), "after:", joined.count())
```
8 instead of 6. Customer 1 is there twice, and has two orders. If you now add up the amounts, Asha's orders count twice.
## Each order as a part of the customer's total
```python
w = Window.partitionBy("customer_id")
orders.withColumn("share", F.round(F.col("amount") / F.sum("amount").over(w), 2)).show()
```
There is no `orderBy` in this window, so the sum is over the whole group.
=== questions
## Which join finds orders with an unknown customer?
`left_anti`.
## After a left join you have more rows than before. What is wrong?
The right side has several rows for one key.
## distinct or row_number?
`distinct` for exact copies. `row_number` when rows have the same key, but different values, and you want to keep one.
## Why is a join sometimes slow?
Rows with the same key must come together, so data moves between the machines. This is the shuffle.
