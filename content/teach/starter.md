=== idea
### One notebook for many files
You have now loaded orders in three ways. The next project will have customers, or invoices, or measurements. The steps are always the same: load new files, clean them, put bad rows aside, keep the newest row for each key, and answer a question. Only a few things are different:

| Different for each source | In the notebook |
|---|---|
| Where do the files arrive? | `FILES` |
| What makes a row unique? | `KEY` |
| Which column says what is newer? | `NEWEST` |
| How is each column cleaned? | `COLUMNS` |
| Which rows are good? | `GOOD_ROW` |
| What do people want to know? | `QUESTION` |

So the notebook has all of these in the first cell. The other cells don't change. This is called **configuration**: the settings are separate from the code. If you find a mistake in the code, you correct it once.

### Put bad rows aside
Until now, bad rows were left out, and a query listed them. Here they go into their own table, with the original row. This is often called a **quarantine** table. You can count them each day, send them to the supplier, and load them again when they are corrected.

### Generated SQL
The notebook puts the SQL text together from your settings, with Python **f-strings**: `f"SELECT ... FROM {bronze}"` puts the value of `bronze` into the text. This is useful for names of tables and columns, which can't be parameters. But never put text from a stranger into SQL in this way. They could write their own commands into it. This is called **SQL injection**. For values, use parameters.
=== steps
## Put the files in place
Do: Under **Practice files**, click **Put it there for me** at both files.
Happens: Both order files are in the volume `landing`. If the volume wasn't there, the button made it.
Where: **Catalog**, `workspace`, `shop_demo`, `landing`.
Why: The notebook reads the whole folder. If you did lessons 4 and 11, both files are already there, and the button only replaces them with the same content.
## Run all
Do: Click **Open the notebook**, and then **Run all**.
Happens: The last line says: Bronze 7 rows, Silver 4, bad 1.
Where: **Catalog**, `workspace`, `shop_demo`. Look for the four tables that begin with `starter_orders`, and the volume `starter_orders_state`.
Why: 7 rows arrived. One is bad (`abc`), one is an exact copy, and one is an older version of order 1. 7 - 1 - 1 - 1 = 4.
## Run it again
Do: Click **Run all** once more.
Happens: The same numbers.
Why: The checkpoint is in the volume `starter_orders_state`, which the notebook made itself.
## Use your own file
Do: Make a new volume on the page **Ingest data**, and upload a small CSV of your own. Then change the first cell so that it fits. Give `NAME` a new value.
Happens: You get your own Bronze, Silver, Gold, and bad table, with your name at the beginning.
Why: With a new `NAME`, the load gets its own checkpoint. If you keep the old name, the new files land in the old tables. Use only invented or public data here.
=== code
## COLUMNS
A Python **dictionary**: on the left the name of the column, on the right the SQL that cleans it. The notebook makes one long `SELECT` from it. Every rule uses `try_cast`, so that a bad value becomes `NULL`, and doesn't stop the load.
## GOOD_ROW ... IS NOT TRUE
A condition in SQL has three possible results: true, false, and **unknown** (`NULL`). If the amount is `NULL`, then `amount >= 0` is unknown, not false. `WHERE NOT (amount >= 0)` wouldn't find that row, and it would be lost. `IS NOT TRUE` finds both: false and unknown. Remember this one. It is behind many missing rows.
## to_json(struct(*)) AS original_row
Packs the complete original row into one text column. So the table for bad rows has the same form for every source.
## QUESTION with {silver}
A text with a hole in it. The last cell fills the hole with the real name of the Silver table, and saves the result as Gold.
=== try
## Look at the bad row
```sql
SELECT * FROM workspace.shop_demo.starter_orders_bad;
```
You see the whole row as it arrived, with its file and its time.
## Make the rule stricter
In the first cell, change the rule to `GOOD_ROW = "order_date IS NOT NULL AND amount >= 60"`, and run all. The table with bad rows now has more rows. But Silver still has the orders with small amounts, because `MERGE` never deletes. To apply a new rule to old rows, drop the Silver table first: `DROP TABLE workspace.shop_demo.starter_orders_silver`. Then run all again. Change the rule back afterwards, and do the same once more.
=== questions
## Why are the settings in one cell?
So that the code stays the same for all sources. A correction in the code then helps all of them.
## Why does the notebook keep bad rows?
Somebody has to know about them, and they can be loaded again when they are repaired.
## amount is NULL. Is amount >= 0 false?
No, it is unknown. So neither `WHERE amount >= 0` nor `WHERE NOT (amount >= 0)` finds the row.
