=== idea
### Two different questions
**Medallion** says how **clean** the data is: Bronze, Silver, Gold. A **star schema** says how the tables are **shaped** for reports. You can use both: the star is usually in Gold.

### Facts and dimensions

- A **fact table** holds events with numbers: an order, a payment, a click. It is long, and it grows every day.
- A **dimension table** describes who, what, where, and when: customers, products, cities, days. It is short, and it changes slowly.

```
             dim_customer
                  |
dim_product - fact_orders - dim_date
                  |
              dim_store
```

The fact is in the middle, and the dimensions are around it. That looks like a star. If a dimension is split again, for example the city into a table of countries, people call it a **snowflake schema**. It has nothing to do with the product Snowflake. Not sure? Take the star, because it needs fewer joins.

### Say what one row means
Before you make a fact table, finish this sentence: "One row is one ...". One order? One item in an order? One day for each shop? This is called the **grain**. Most wrong totals come from a join of tables with a different grain.

### Keys
A key joins a fact to its dimension. Use a number or an ID, and never a name: two people can be called Ana Lopez. If a customer moves and you keep both cities (SCD2), each **version** of the customer gets its own key, a **surrogate key**. Then an old order still finds the old city.

### Why not one wide table?

| Shape | Good | Not so good |
|---|---|---|
| **One table for each question**, such as `daily_sales` | Very simple and fast | It answers only this one question |
| **Star schema** | A new question needs only a new query | You need joins |
| **One wide table** with everything | No joins | The city of a customer is there a thousand times, and changes in a thousand rows |

A traditional warehouse has similar steps: Stage is near Bronze, Core is near Silver, and the Marts are near Gold.
=== steps
## Make the star
Do: Click **Open the query**, and click **Run**.
Happens: Two dimensions, `dim_customer` with 3 rows and `dim_product` with 2 rows, and `fact_sales` with 5 rows.
Where: **Catalog**, `workspace`, `star_lab`.
Why: In `fact_sales`, one row is one product in one order. Say this sentence for each table that you make.
## Ask three questions
Do: Look at the three results: by city, by category, and by city and category.
Happens: Boston has 170 and Austin has 85. Books have 85, and games have 170.
Why: The tables didn't change. Only the query did. That is the strength of a star.
## See what a wrong grain does
Do: Look at the last two results.
Happens: The right total is 255. After the join with a customer table in which Ana is there twice, it is 425.
Why: Each of her rows found two partners, so it counts twice. The query didn't fail. So check that each dimension has one row for each key.
=== code
## JOIN ... USING (customer_key)
Short for `ON f.customer_key = c.customer_key`. The column is in the result only once.
## GROUP BY c.city, p.category
You take the numbers from the fact table, and the words to group by from the dimensions. Nearly every report has this form.
=== try
## Check a dimension
```sql
SELECT customer_key, count(*) AS times
FROM workspace.star_lab.dim_customer
GROUP BY customer_key
HAVING count(*) > 1;
```
No rows is the right answer. Run this check in your job, before the report is built.
## Find sales without a customer
```sql
INSERT INTO workspace.star_lab.fact_sales VALUES (5, 99, 1, DATE'2026-03-03', 10);
SELECT f.* FROM workspace.star_lab.fact_sales f
LEFT ANTI JOIN workspace.star_lab.dim_customer c USING (customer_key);
DELETE FROM workspace.star_lab.fact_sales WHERE order_id = 5;
```
Customer 99 is unknown. A normal join would drop the 10 from every report, and nobody would notice.
=== questions
## Does Medallion replace the star schema?
No. Medallion is about quality, and the star is about shape. The star usually lives in Gold.
## What is the grain of a table?
What one row means, such as "one product in one order".
## Your total is too high after a join. What do you check?
Whether the key is there more than once in the dimension.
## Why isn't the name of a customer a good key?
Two people can have the same name, and a name can change.
