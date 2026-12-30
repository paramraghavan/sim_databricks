=== idea
### Tables that arrive complete
Orders arrive as changes: a few new rows each day. Other data arrives **complete**: a list of all cities, all currencies, or all products, once a month. Such a small list is called a **lookup table** or reference table.

With a complete list you don't need a `MERGE`. The new list simply replaces the old one. If a city isn't in the new list, it is gone. This way of loading is called a **full refresh**.

| | Changes | Complete list |
|---|---|---|
| What arrives | New and changed rows | Every row |
| A row is missing | Nothing has happened to it | It was removed |
| Command | `MERGE` | `INSERT OVERWRITE` |

Always ask the supplier which of the two you get. If you treat a list of changes as a complete list, you delete nearly everything.

### Check first, then replace
Replacing is dangerous. If the file is empty, or was cut off in the middle, you replace a good table with a bad one. So the new list first goes into a waiting place, called a **staging table**. There you check it. Only when all of the checks are right, it replaces the real table.

```
new list  ->  staging table  ->  checks  ->  real table
                                   |
                                   stop here if something is wrong
```

### In one transaction
`INSERT OVERWRITE` is one single change of the Delta table. Readers see the old list or the new list, but never an empty table. And because it is a version, you can go back.
=== steps
## Make the current table
Do: Click **Open the notebook**, and run the first cell.
Happens: The table `city_state` has Austin, Denver, and Boise.
Where: **Catalog**, `workspace`, `shop_demo`, `city_state`.
Why: This is the list of last month. Reports use it now.
## The new list arrives
Do: Run the second cell.
Happens: The staging table `city_state_new` has 3 rows. ` Denver ` has spaces, `co` has small letters, Portland is new, and Boise is gone.
Where: **Catalog**, `workspace`, `shop_demo`, `city_state_new`.
Why: Nothing has happened to the real table yet. If the new list is bad, you just stop here.
## Check it, and replace
Do: Run the third cell.
Happens: Both checks are right. Then the table is replaced. The result is Austin, Denver, and Portland, all of them clean.
Why: The checks and the replacement are in one cell. If a check fails, the cell stops, and the `INSERT OVERWRITE` below it never runs.
## Run everything again
Do: Click **Run all**.
Happens: The same result.
Why: A full refresh is idempotent by nature: the same list gives the same table.
=== code
## assert_true(count(*) >= 3, 'The new list is too short')
Choose a number that fits your data. If the table normally has 200 countries, 150 is a sign that something is wrong. Many teams compare with the current table: "not less than 90 percent of the rows that we have".
## count(*) = count(DISTINCT city_id)
`count(*)` counts all rows. `count(DISTINCT city_id)` counts the different ids, and leaves out `NULL`. If both are equal, no id is missing, and none is there twice. This one line checks the key of any table.
## INSERT OVERWRITE
Replaces all rows, and keeps the table: its columns, its comments, and its permissions. `CREATE OR REPLACE TABLE` could also change the columns. For a table that others use, `INSERT OVERWRITE` is safer, because the columns must fit.
=== try
## Send a bad list
```sql
CREATE OR REPLACE TABLE workspace.shop_demo.city_state_new AS
SELECT * FROM VALUES (1, 'Austin', 'TX'), (1, 'Austin', 'TX'), (2, 'Denver', 'CO') AS file(city_id, city, state);

SELECT assert_true(count(*) = count(DISTINCT city_id), 'A city_id is missing or there twice')
FROM workspace.shop_demo.city_state_new;
```
The check stops with your message. Now look at `workspace.shop_demo.city_state`. It still has the good list.
## Bring Boise back
```sql
DESCRIBE HISTORY workspace.shop_demo.city_state;
SELECT * FROM workspace.shop_demo.city_state VERSION AS OF 1;
```
Version 1 is the first list, from the first run. With `RESTORE TABLE ... TO VERSION AS OF 1` you could make it the current one.
=== questions
## When do you use INSERT OVERWRITE, and when MERGE?
`INSERT OVERWRITE` when the complete list arrives. `MERGE` when only changes arrive.
## Why is there a staging table?
So that you can check the new data before anybody sees it, and stop without having broken anything.
## The new file is empty, and you have no checks. What happens?
The table is replaced by nothing. Every report that joins with it loses its rows, and there is no error.
