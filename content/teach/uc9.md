=== idea
### Who may see what?
Unity Catalog checks the permissions for every query, in SQL and in Python, in notebooks and in dashboards. The rule at the beginning is simple: **nobody sees anything until somebody allows it.** Only the owner of an object has all rights on it.

### Groups, not people
Give rights to **groups**, such as `analysts`, and put people into the groups. When somebody changes teams, you change the group once, and not forty tables.

### You need the whole way
Think of a building. To read a book, you must be allowed into the building, into the room, and to open the book:

| Right | In the picture |
|---|---|
| `USE CATALOG` on `shop` | Into the building |
| `USE SCHEMA` on `shop.gold` | Into the room |
| `SELECT` on the table, or on the whole schema | Open the book |

If one of the three is missing, the query fails. That is the most common question about permissions: "I have `SELECT`, and it still doesn't work."

Rights flow down. `SELECT` on a schema is valid for all of its tables, also for those that somebody makes tomorrow.

### The rights that you use most

| Right | Allows |
|---|---|
| `SELECT` | Read a table |
| `MODIFY` | Add, change, and delete rows |
| `CREATE TABLE`, `CREATE VOLUME` | Make new things in a schema |
| `READ VOLUME`, `WRITE VOLUME` | Read and write files |

Give as little as possible. This is called **least privilege**. Analysts normally get Gold, and not Silver or Bronze.

### Hide a column
Sometimes people need a table, but not every column of it. A **column mask** is a function that runs each time somebody reads the column. It looks at who is asking, and returns the real value or `***`. A **row filter** does the same for rows: a manager in the west sees only the west.

The data itself isn't changed. So there is one table for everybody, and no copies with different columns that slowly become different.
=== steps
## Give the rights
Do: Look at **Run as** at the top right. It must say `You (owner)`. Click **Open the query**, and then **Run**.
Happens: The group `analysts` gets three rights. `SHOW GRANTS` lists them. Then a mask function is made, and put on the column `customer`. You still see the names, because you are in the group `support`.
Where: **Catalog**, `shop`, `silver`, `orders`. The tab with the permissions shows who may use the table.
Why: The three grants are the building, the room, and the book. The third one is on the whole schema `gold`.
## Become Ana
Do: Change **Run as** to `ana (analyst)`. Make a new query, and run `SELECT * FROM shop.gold.daily_revenue`. Then run `SELECT * FROM shop.silver.orders`.
Happens: The first one works. The second one is refused with `INSUFFICIENT_PERMISSIONS`. The message says which right is missing.
Why: Always test with the eyes of the other person. The owner sees everything, so the owner never notices a missing right. In real Databricks you can't change into another person. You ask them, or you use a test user.
## Let analysts read Silver, too
Do: Change back to `You (owner)`. Run the two grants below. Then become Ana again, and read `shop.silver.orders`.
```
GRANT USE SCHEMA ON SCHEMA shop.silver TO `analysts`;
GRANT SELECT     ON SCHEMA shop.silver TO `analysts`;
```
Happens: Ana sees the orders now, but `customer` shows `***`.
Why: The right opens the table. The mask still hides the column. They are two separate checks.
## Change back
Do: Set **Run as** to `You (owner)` again.
Happens: You see everything.
Why: If you forget this, the next lesson fails with an error about permissions.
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
REVOKE USE SCHEMA ON SCHEMA shop.silver FROM `analysts`;
SHOW GRANTS ON SCHEMA shop.silver;
```
Ana still has `SELECT` on Silver. Become Ana, and try it. She can't read the table, because she can't enter the room. Then give the right back, so that the check on this page works.
## A filter for rows
As `You (owner)`:
```sql
CREATE OR REPLACE FUNCTION shop.silver.only_paid(status STRING)
RETURN is_account_group_member('support') OR status = 'paid';

ALTER TABLE shop.silver.orders SET ROW FILTER shop.silver.only_paid ON (status);
```
Now read the table as You, and as Ana. Ana sees fewer rows, and no message tells her so. Remove it again with `ALTER TABLE shop.silver.orders DROP ROW FILTER`.
=== questions
## An analyst has SELECT on a table and gets an error. What do you check?
`USE SCHEMA` on the schema, and `USE CATALOG` on the catalog.
## Why do you give rights to groups?
People come and go. With groups you change one membership, and not many tables.
## What is the difference between a mask and a separate table without the column?
With a mask there is one table, and it can't become different from a copy. The rule is in one place.
## Somebody makes a new table in shop.gold. Can the analysts read it?
Yes. They have `SELECT` on the schema, and it is valid for new tables, too.
