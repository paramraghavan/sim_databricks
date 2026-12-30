=== idea
### Why another table?
Silver has every order. The manager asks one question every morning: **how much did we sell on each day?** You could write this query in each report. But then one report counts cancelled orders, another one doesn't, and people argue about the numbers.

So the answer gets its own small table, in **Gold**. The rule "only paid orders count" is written in one place, and all reports use it.

### The grain of a table
Before you build a table, say in one sentence what one row means. This is called the **grain**:

| Table | One row is |
|---|---|
| `orders_bronze` | one line of a file |
| `orders_silver` | one order |
| `daily_sales` | one day |

If you can't say it in one sentence, the table isn't clear yet. Most wrong sums come from mixing two grains, such as an order with its many payments.

### Rebuild or update?
Here the Gold table is built again from the beginning each time. This is simple, and always right, because it doesn't depend on what was there before. Do it as long as it is fast enough. For very large tables there are other ways: rebuild only some days, or let a pipeline keep the table up to date.

### What is a dashboard?
A dashboard is a page with charts. Each chart belongs to a query. In Databricks a dashboard has two states: a **draft**, which you edit, and a **published** version, which other people see. So nobody sees your half-finished work.

A dashboard gets its numbers from a **SQL warehouse**. That is compute for SQL. It starts when somebody opens the dashboard, and stops when nobody needs it.

### The dashboard is slow: what to check
1. Was the warehouse stopped? The first query waits for it to start.
2. Do queries wait in a line? Then allow more clusters, and not a larger size.
3. Is one query slow by itself? Look at how many rows it reads, and how few it returns.
4. Does it read Silver or Bronze? Build a Gold table for this question.
5. Does it say `SELECT *`? Choose only the columns that you need.
=== steps
## Build the Gold table
Do: Click **Open the query**, and then **Run**.
Happens: `daily_sales` has one row: March 1, 2 paid orders, 180 dollars.
Where: **Catalog**, `workspace`, `shop_demo`, `daily_sales`.
Why: Silver has 3 orders, but order 4 is cancelled. 100 + 80 = 180.
## Make a dashboard
Do: Click **Open Dashboards**, and make a new one. Click **Add a visualization**, and use this query: `SELECT * FROM workspace.shop_demo.daily_sales`
Happens: The page runs the query, and offers its columns for the chart.
Where: The page **Dashboards**, in the menu under SQL.
Why: The query is very short, because the thinking was done in Gold. Dashboards with long queries are slow, and hard to check.
## Choose the chart
Do: Choose `Bar`, `order_date` for X, and `revenue` for Y. Write the title `Paid sales per day, in dollars`.
Happens: You see one bar of 180.
Why: A good title says what is counted, and in which unit. "Sales" alone leaves both open.
## Publish it
Do: Click **Publish**.
Happens: The published version now shows what you see. Later changes stay in the draft until you publish again.
Why: Readers get a page that doesn't change while they look at it.
=== code
## WHERE status = 'paid'
This is the business rule. It works only because Silver made `PAID` and `paid` the same. Try to imagine the same query on Bronze: it would find one order less, and no error would tell you.
## count(*) and sum(amount)
Two numbers for each day. The number of orders isn't decoration. If the revenue is strange, it shows whether there were few orders, or small ones.
## CREATE OR REPLACE TABLE
Builds the table again, in one step. A reader sees either the old table or the new one, and never an empty one. If you first delete and then insert, there is a moment without data.
=== try
## Check Gold against Silver
```sql
SELECT (SELECT sum(amount)  FROM workspace.shop_demo.orders_silver WHERE status = 'paid') AS silver,
       (SELECT sum(revenue) FROM workspace.shop_demo.daily_sales) AS gold;
```
Both must be the same. This is called a **reconciliation**. Lesson 5 puts this check into the daily job.
## What if everything counts?
```sql
SELECT order_date, status, count(*) AS orders, sum(amount) AS amount
FROM workspace.shop_demo.orders_silver
GROUP BY order_date, status;
```
Now one row is one day **and** one status. The grain has changed. If somebody adds up this table, they count the cancelled order as a sale.
=== questions
## What is the grain of a table?
What one row means. For `daily_sales`, one row is one day.
## Why does the dashboard read Gold and not Silver?
The rule for "sales" is written once, all reports agree, and the query is small and fast.
## What is the difference between a draft and a published dashboard?
You edit the draft. Others see the published version, until you publish again.
