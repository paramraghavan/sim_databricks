=== known
| You know | In Databricks |
|---|---|
| Rights on folders and buckets | Rights on tables, with `GRANT`, as in a database |
| A copy of the table without the private columns | One table with a **mask**: some people see `***` |
=== idea
### Three rights to read, and a mask to hide
![To read a table, Ana needs three rights: use the catalog, use the schema, and select from the table. A mask then hides one column from her](/static/img/l-uc9.svg)

You made the tables, so you are their owner and see everything. Your colleagues see nothing until somebody allows it. Unity Catalog checks this for every query, in SQL and in Python.

Give rights to **groups**, such as `analysts`, and not to single people. And give as little as possible: analysts normally get Gold, and not Silver or Bronze.
=== steps
## Give the rights
Do: Look at **Run as** at the top right. It must say `You (owner)`. Click **Open the query**, and then **Run**.
Happens: The group `analysts` may read `daily_sales`. `SHOW GRANTS` lists the rights. Then a mask is put on the column `customer` of `orders_silver`. You still see the names, because you are in the group `support`.
Where: **Catalog**, `workspace`, `shop_demo`, `daily_sales`, the tab **Permissions**.
Why: The three grants are the building, the room, and the book.
## Become Ana
Do: Change **Run as** to `ana (analyst)`. In the **SQL editor**, click **New**, and run `SELECT * FROM workspace.shop_demo.daily_sales`. Then run `SELECT * FROM workspace.shop_demo.orders_silver`.
Happens: The first one works. The second one is refused with `INSUFFICIENT_PERMISSIONS`. The message says which right is missing.
Why: The owner never notices a missing right, so test with the eyes of the other person. **Run as** exists only in this simulator. In real Databricks you ask your colleague, or use a test user.
## Let analysts read Silver, too
Do: Change back to `You (owner)`, and run the grant below. Then become Ana again, and read `workspace.shop_demo.orders_silver`.
```
GRANT SELECT ON TABLE workspace.shop_demo.orders_silver TO `analysts`;
```
Happens: Ana sees the orders now, but `customer` shows `***`.
Why: The right opens the table, and the mask still hides the column. They are two separate checks.
## Change back
Do: Set **Run as** to `You (owner)` again.
Happens: You see everything.
Why: If you forget this, the next lesson fails with an error about permissions.
=== more
## One GRANT for a whole schema
In a larger project, each layer has its own schema, such as `shop.silver` and `shop.gold`. Then `GRANT SELECT ON SCHEMA shop.gold` is enough for all of its tables, also for those that somebody makes tomorrow. Rights flow down.
## Groups, not people
Give rights to **groups**, such as `analysts`, and put people into the groups. When somebody changes teams, you change the group once, and not forty tables.
## The rights that you use most
| Right | Allows |
|---|---|
| `SELECT` | Read a table |
| `MODIFY` | Add, change, and delete rows |
| `CREATE TABLE`, `CREATE VOLUME` | Make new things in a schema |
| `READ VOLUME`, `WRITE VOLUME` | Read and write files |

Give as little as possible. This is called **least privilege**. Analysts normally get Gold, and not Silver or Bronze.
=== code
## GRANT ... ON ... TO
The form is always: which right, on what, for whom. The marks around `analysts` are backticks. They are needed when a name has special characters, such as an email address. `REVOKE ... FROM` takes a right away.
## CREATE FUNCTION ... RETURN CASE WHEN
A function in SQL that is stored in the schema, like a table. `is_account_group_member('support')` is true if the person who runs the query is in this group. The function decides anew for each query.
## ALTER COLUMN customer SET MASK
Connects the function with the column. From now on, nobody can go around it: also not with `SELECT *`, with PySpark, or with a dashboard. `ALTER COLUMN customer DROP MASK` removes it.
=== try
## Take a right away
As `You (owner)`:
```sql
REVOKE USE SCHEMA ON SCHEMA workspace.shop_demo FROM `analysts`;
```
Ana still has `SELECT`. Become Ana, and try it: she can't read the table, because she can't enter the room. Then give the right back with `GRANT USE SCHEMA ON SCHEMA workspace.shop_demo TO `analysts``, so that the check on this page works.
## A filter for rows
As `You (owner)`:
```sql
CREATE OR REPLACE FUNCTION workspace.shop_demo.only_paid(status STRING)
RETURN is_account_group_member('support') OR status = 'paid';

ALTER TABLE workspace.shop_demo.orders_silver SET ROW FILTER workspace.shop_demo.only_paid ON (status);
```
Now read the table as You, and as Ana. Ana sees fewer rows, and no message tells her so. Remove it again with `ALTER TABLE workspace.shop_demo.orders_silver DROP ROW FILTER`.
=== questions
## An analyst has SELECT on a table and gets an error. What do you check?
`USE SCHEMA` on the schema, and `USE CATALOG` on the catalog.
## Why do you give rights to groups?
People come and go. With groups you change one membership, and not many tables.
## What is the difference between a mask and a separate table without the column?
With a mask there is one table, and it can't become different from a copy. The rule is in one place.
## Does a grant on daily_sales also open orders_silver?
No. A right on one table counts only for this table. The same right on the schema would open all tables in it.
