=== idea
### Write it once, for every table
The lesson [Keep history with SCD1 or SCD2](#/learn/uc8) showed SCD1 and SCD2 in SQL, for one table of customers. In a project you have ten such tables: customers, products, shops, employees. The `MERGE` is always the same. Only the names are different: the key, the date, and the columns to watch.

So here the `MERGE` becomes a **function**, and the names become its arguments:

```
apply_scd2(updates, table, key="customer_id", order_col="changed_on", track=["name", "city"])
```

A function that is tested once is better than ten copies, of which one has a mistake.

### A short reminder

| | SCD1 | SCD2 |
|---|---|---|
| The old value | is replaced | is kept, with `valid_from` and `valid_to` |
| Rows for a customer who moved | 1 | 2 |
| Question that it answers | What is true now? | What was true on that day? |

If this is new to you, do [Keep history with SCD1 or SCD2](#/learn/uc8) first. It goes through the idea slowly.

### Which columns do you watch?
In SCD2, a new row is made only when a **tracked** column changes. If you track the city, a move makes a new row. If you also track "last login", you get a new row each day, and the table explodes. Track only what somebody will ask about.

### A function should refuse bad input
If the updates have two rows for the same customer, SCD2 can't know which one is right. The function checks this at the beginning, and stops with a clear message. That is better than a strange error from deep inside Spark.
=== steps
## Prepare
Do: Click **Open the notebook**, and run the cells up to the one with `customer_rows`.
Happens: Two tables with Ana and Ben, and a DataFrame with the news of March 10.
Where: **Catalog**, `workspace`, `pyspark_lab`. The names begin with `customers_scd1_` and `customers_scd2_`.
Why: The data is the same as in that lesson. So you can compare the results.
## SCD1
Do: Run the cell under **SCD1**.
Happens: Three customers. Ana lives in Denver.
Why: The function first keeps the newest row for each key, so it also works if the updates have several rows for one customer.
## SCD2
Do: Run the cell under **SCD2**.
Happens: Four rows. Ana has one for Austin, with an end date, and one for Denver.
Why: Read the function from the end: `merge` with two cases. Everything above it only prepares the source.
## Use the right version
Do: Run the last cell.
Happens: Austin 100, and Denver 50.
Why: The `assert` checks that no sale found two versions. If the date ranges overlapped, a sale would count twice.
=== code
## f"t.{key} = s.{key}"
An f-string that puts the name of the key into the condition. For `key="customer_id"` it becomes `t.customer_id = s.customer_id`. The names come from you, not from a stranger, so this is safe.
## <=>
The equal sign that knows `NULL`. `NULL <=> NULL` is true, and `NULL <=> 'Austin'` is false. In SQL you can also write `IS NOT DISTINCT FROM`.
## merge_key
As in the SQL lesson: changed customers are in the source twice. One copy has its key, and ends the old row. The other has `NULL`, matches nothing, and is inserted.
## raise ValueError
Stops the function with your message. In a job, the task then fails, and somebody hears about it.
=== try
## Run the update again
Add a cell at the end of the notebook:
```python
apply_scd2(updates, scd2_table, "customer_id", "changed_on", ["name", "city"])
print(spark.table(scd2_table).count())
```
Still 4 rows.
## Give it two rows for the same customer
```python
twice = customer_rows([(2, "Ben", "Reno", "2026-04-01"), (2, "Ben", "Salem", "2026-04-02")])
apply_scd2(twice, scd2_table, "customer_id", "changed_on", ["name", "city"])
```
The function refuses: `More than one row for the same customer_id`. The table is unchanged.
=== questions
## Why is this a function and not ten queries?
A correction then helps all of the tables, and you can test it.
## Which columns do you track in SCD2?
Only those whose old value somebody will ask for.
## Do I have to write this on Databricks?
In a pipeline, no. `AUTO CDC` does it. Outside of a pipeline, a function such as this one is common.
