=== known
| You know | In Databricks |
|---|---|
| `MERGE` or an upsert: the new value replaces the old one | The same. This is called **SCD1** |
| A history table with a start date and an end date | The same, with one `MERGE`. This is called **SCD2** |
=== idea
### Ana moves. Which city gets her old sales?
![Ana lives in Austin until March 10, and then in Denver. She buys for 100 dollars in February, and for 50 in April. SCD1 has one row for Ana, Denver, and the report says Denver 150. SCD2 has two rows with dates, and the report says Austin 100 and Denver 50](/static/img/l-uc8.svg)

Both answers are right, for different questions. But you can give the second one only if you kept the old city.

**SCD** means slowly changing dimension: a table about people or things that change now and then. **SCD1** replaces the old value. **SCD2** keeps it, with its dates.

### SCD2 needs two rows from one change
![The update says that Ana lives in Denver now. One copy with the key 1 finds the Austin row, and ends it. A second copy with the key NULL finds nothing, so it is added as the new Denver row](/static/img/l-scd-merge.svg)

`MERGE` does only one thing with each row that arrives. So a changed customer goes in twice.
=== steps
## Make the tables
Do: Click **Open the notebook**, and run the first cell.
Happens: Two customer tables with the same two people, a table with the news of March 10, and two sales of Ana.
Where: **Catalog**, `workspace`, `shop_demo`. The new tables are `customers_scd1`, `customers_scd2`, `customer_updates`, and `customer_sales`.
Why: In the news, Ana moved, Ben is the same, and Cy is new. These are the three cases that every such load must handle.
## SCD1
Do: Run the next cell.
Happens: Three rows. Ana lives in Denver. Austin is gone.
Why: It is the `MERGE` that you know from lesson 6.
## SCD2
Do: Run the next cell.
Happens: Four rows. Ana has two: Austin, which ended on March 10, and Denver, which is current. Ben still has one row.
Why: For Ana, two things must happen: end the old row, **and** add a new one. A `MERGE` can do only one thing with each source row. So Ana is in the source twice.
## The same report, two answers
Do: Run the next cell.
Happens: With SCD1: Denver 150. With SCD2: Austin 100, and Denver 50.
Why: Both are right. The first one asks where the customers live now. The second one asks where they lived when they bought. Agree with the people who read the report which one they mean.
## Check
Do: Run the last cell.
Happens: No rows.
Why: Each customer must have exactly one current row. If somebody has two, every join counts their sales twice.
=== more
## SCD1 or SCD2, side by side
| Type | What happens to the old value | Rows for Ana | Use it when |
|---|---|---|---|
| **SCD1** | It is replaced | 1 | Only today matters, or the old value was a mistake |
| **SCD2** | It is kept, with its dates | 2 | Somebody asks what was true on a day in the past |
## What an SCD2 table looks like
| customer_id | city | valid_from | valid_to | is_current |
|---|---|---|---|---|
| 1 | Austin | 2026-01-01 | 2026-03-10 | false |
| 1 | Denver | 2026-03-10 | NULL | true |

The first row says: from January 1, and **before** March 10, it was Austin. The second row has no end yet. The end of one row is the beginning of the next, so there is no gap, and no day belongs to both.
## Can't time travel do this?
Delta keeps old versions of a table, but only for some days, until the old files are cleaned up. And a version is about when **you loaded** the row, not about when Ana moved. SCD2 is part of your data, and stays as long as you want.
=== code
## The UNION ALL in the SCD2 MERGE
This is the second picture, as code:

1. The first part has every update once, with `merge_key` = the customer's id. For Ana, it finds her current row, and ends it. For Cy, it finds nothing, and adds him.
2. The second part has only the people who changed, with `merge_key` = `NULL`. `NULL` is never equal to anything. So this copy never matches, and is inserted as the new row.

Read the two parts again with this in mind. After that, you can read every SCD2 script.
## IS DISTINCT FROM
Compares two values, and treats `NULL` as a normal value. `NULL <> 'Austin'` is unknown, so a change from "no city" to "Austin" would be missed. `NULL IS DISTINCT FROM 'Austin'` is true.
## The join with dates
```
ON  s.customer_id = c.customer_id
AND s.order_date >= c.valid_from
AND (s.order_date < c.valid_to OR c.valid_to IS NULL)
```
Find the row that was true on the day of the order. Look at `>=` and `<`. If both had an equal sign, an order on March 10 would match two rows, and count twice. This is called a **point-in-time join**.
=== try
## Run the SCD2 cell again
Run the cell with the second `MERGE` once more. There are still four rows, because the city is no longer different. The load is idempotent.
## Where did everybody live on February 15?
```sql
SELECT name, city
FROM workspace.shop_demo.customers_scd2
WHERE valid_from <= DATE'2026-02-15'
  AND (valid_to > DATE'2026-02-15' OR valid_to IS NULL);
```
Ana is in Austin, and Ben in Boise. Cy isn't there yet. Change the date to April, and run it again.
=== questions
## SCD1 or SCD2?
SCD1 if only the newest value matters. SCD2 if somebody asks what was true in the past. If you aren't sure, ask: "When a customer moves, should last year's report change?"
## Why does a changed customer appear twice in the source of the MERGE?
One copy ends the old row. The other copy is inserted as the new row.
## Why is valid_to not included in the range?
Because it is the first day of the next row. Otherwise that day would belong to two rows.
## Can a pipeline do this for me?
Yes. `AUTO CDC` with `STORED AS SCD TYPE 2` keeps the dates for you.
