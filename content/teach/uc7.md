=== known
| You know | In Databricks |
|---|---|
| Full load: truncate the table, and load it again | `INSERT OVERWRITE`: one step. Readers never see an empty table |
| Incremental load: only what is new or changed | `COPY INTO` for new files (lesson 5), and `MERGE` for changed rows (lesson 6) |
=== idea
### The same file, two ways to load it
The shop also has a list of its cities. Such a small list is called a **lookup table**. Once a month, a new list arrives, and Boise isn't in it. Is Boise gone, or did just nothing change there?

![The table has Austin, Denver, and Boise. The new file has Austin, Denver, and Portland. An incremental load with MERGE keeps Boise and adds Portland. A full load with INSERT OVERWRITE has only the three cities of the file, so Boise is gone](/static/img/l-uc7.svg)

Ask the people who send the file: is it **everything**, or only the **changes**? If you do a full load with a file of changes, you delete nearly the whole table.

### Check first, then replace
A full load is simple, but one bad file can empty a good table. So the new list waits in a **staging table** until you have checked it.

![The new list goes into a staging table. If the checks are right, it replaces the real table in one step. If not, the load stops, and the real table keeps the old list](/static/img/l-check.svg)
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
=== more
## Full load or incremental load?
| | Full load | Incremental load |
|---|---|---|
| Take it for | Small tables that arrive complete: cities, currencies, products | Large tables that grow: orders, events |
| Good | Simple. Removed rows disappear by themselves | Fast, because it reads only what is new |
| Take care | Slow and expensive for a large table | You need a key, and a rule for removed rows |

Many tables use both: one full load at the start, and then only the changes. The lesson [Bring data in](#/learn/ingest) shows that.
## Why readers never see an empty table
`INSERT OVERWRITE` is one single change of the Delta table. Readers see the old list or the new list, but never an empty table. And because it is a version, you can go back.
=== code
## assert_true(count(*) >= 3, 'The new list is too short')
Choose a number that fits your data. If the table normally has 200 countries, 150 is a sign that something is wrong. Many teams compare with the current table: "not less than 90 percent of the rows that we have".
## count(*) = count(DISTINCT city_id)
`count(*)` counts all rows. `count(DISTINCT city_id)` counts the different ids, and leaves out `NULL`. If both are equal, no id is missing, and none is there twice. This one line checks the key of any table.
## INSERT OVERWRITE
Replaces all rows, and keeps the table: its columns, its comments, and its permissions. `CREATE OR REPLACE TABLE` could also change the columns. For a table that others use, `INSERT OVERWRITE` is safer, because the columns must fit.
=== try
## The same in PySpark
Add a cell to the notebook, and run it:
```python
%python
new = spark.sql("""SELECT city_id, trim(city) AS city, upper(trim(state)) AS state
                   FROM workspace.shop_demo.city_state_new""")
assert new.count() >= 3, "The new list is too short"
new.write.mode("overwrite").saveAsTable("workspace.shop_demo.city_state")
display(spark.table("workspace.shop_demo.city_state"))
```
It is the same full load, with the check as an `assert`.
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
## When do you do a full load, and when an incremental one?
A full load, with `INSERT OVERWRITE`, when the complete list arrives and it is small. An incremental load, with `MERGE`, when only changes arrive.
## Why is there a staging table?
So that you can check the new data before anybody sees it, and stop without having broken anything.
## The new file is empty, and you have no checks. What happens?
The table is replaced by nothing. Every report that joins with it loses its rows, and there is no error.
