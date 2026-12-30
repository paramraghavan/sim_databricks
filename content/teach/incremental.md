=== idea
### Auto Loader
`COPY INTO` loads new files with SQL. **Auto Loader** does the same in PySpark, and it is made for more files: millions of them, also when they arrive all day. In code it is a normal Spark reader with the format `cloudFiles`.

### A stream that stops
Auto Loader uses **Structured Streaming**. The idea of streaming is simple: treat the folder as a table that grows. Each time you look, you process only what was added since the last time.

You don't have to let it run all day. `trigger(availableNow=True)` means: process everything that is new, and then stop. So you can start it once a day in a job, and pay only for these minutes. You still have the memory of a stream.

### The checkpoint
The memory is a folder, called the **checkpoint**. After each step, the stream writes there which files are done.

```
/Volumes/workspace/bronze/files/              the files that arrive
/Volumes/workspace/bronze/progress/orders/    the checkpoint: what is done
```

Three rules for checkpoints:

- Each stream has its own checkpoint. Two streams must never share one.
- Never delete it without thinking. Without it, the stream begins from the start, and loads every file again.
- Keep it in a volume, not on the disk of the machine. The machine disappears after the job.

### New columns
One day the supplier adds a column. Auto Loader stores the columns that it knows in the `schemaLocation`. When a new one appears, it notes it, stops with an error, and works after a restart. That is on purpose, so that you hear about it. In a job, one retry is enough. `mergeSchema` then allows the target table to get the new column.

### Only new rows, in every layer
This notebook loads only what is new, from Bronze to Silver too: it takes only the rows whose `loaded_at` is later than the newest one in Silver. Such a value is called a **high-water mark**. With a small table you don't need it. With a billion rows, it is the difference between minutes and hours.
=== steps
## Set up
Do: Click **Open the notebook**. Run the first two code cells.
Happens: You get three schemas, two volumes, and two empty tables. Then a small CSV file with two orders is written into the volume `files`.
Where: **Catalog**, `workspace`, `bronze`. You see the volumes `files` and `progress`.
Why: One volume is for the files, and one is for the checkpoint. `dbutils.fs.put` plays the supplier here. In real life the file comes from somewhere else.
## Files to Bronze
Do: Run the cell under **Step 1**.
Happens: The stream finds one file, adds two rows to `workspace.bronze.orders`, and stops.
Where: **Catalog**, `workspace`, `bronze`, `orders`.
Why: The table wasn't there before. `toTable` made it, with the columns of the file. All of them are text, because Auto Loader doesn't guess types for CSV unless you ask for it.
## Bronze to Silver
Do: Run the three cells under **Step 2**.
Happens: Two temporary views are made, `clean_orders` and `newest_orders`. Then `MERGE` puts two orders into Silver.
Where: **Catalog**, `workspace`, `silver`, `orders`. The two temporary views aren't in the catalog. They live only as long as the notebook's session.
Why: A **temporary view** is only a saved query with a name. It holds no data. It splits a long query into steps that you can look at one by one.
## Silver to Gold
Do: Run **Step 3**, and the cell that shows the three tables.
Happens: March 1 has 2 paid orders, 180 dollars.
Where: **Catalog**, `workspace`, `gold`, `daily_revenue`.
Why: `INSERT OVERWRITE` replaces all rows of Gold in one step, and keeps the table with its columns and permissions.
## The next day
Do: Run the cells under **The next day**. They write a second file, and then the same code runs again.
Happens: Bronze has 4 rows. Order 101 now costs 120, order 103 is new, and Gold has two days: 200 and 60 dollars.
Why: The first file wasn't read again. The checkpoint knows it.
## Run it once more
Do: Run steps 1 to 3 again.
Happens: Nothing changes.
Why: This is the test for every incremental load. Always do it.
=== code
## spark.readStream.format("cloudFiles")

| Line | Meaning |
|---|---|
| `cloudFiles.format` | What kind of files: csv, json, parquet |
| `cloudFiles.schemaLocation` | Where Auto Loader notes the columns |
| `header` | A normal option of the CSV reader |
| `.load(FILES)` | The folder to watch |
## .writeStream ... .toTable(...)
`checkpointLocation` is the memory. `trigger(availableNow=True)` means: do what is new, then stop. `toTable` adds the rows to a table. `awaitTermination()` waits for the end. Without it, the next cell would start while the load is still running.
## The high-water mark
```
WHERE loaded_at > (SELECT coalesce(max(loaded_at), TIMESTAMP '1900-01-01')
                   FROM workspace.silver.orders)
```
Take only the rows that are newer than the newest row in Silver. On the first day Silver is empty, and `max` gives `NULL`. `coalesce` then takes the year 1900 instead, so all rows count as new.
## try_to_timestamp(order_date, 'MM/dd/yyyy')
The date is written the American way. If you don't give the format, the text can't be read as a date. `03/01/2026` can be March 1 or January 3. Only the person who sends the file knows. Ask.
## UPDATE SET * and INSERT *
Short forms for "all columns, by name". They work only if both sides have the same column names.
=== try
## Look into the checkpoint
```python
for f in dbutils.fs.ls("/Volumes/workspace/bronze/progress/orders"):
    print(f.path)
```
You see folders such as `offsets`, `commits`, and `sources`. You never change them by hand. But now you know that the "memory" is nothing more than files.
## Add a bad row
```python
dbutils.fs.put("/Volumes/workspace/bronze/files/2026-03-03_0700.csv",
"""order_id,order_date,amount,status
104,03/03/2026,abc,paid
""", True)
```
Run step 1, and then the last cell of the notebook, **Rows that can't be used**. The row is in Bronze and in that list. After steps 2 and 3, Silver and Gold are the same as before.
=== questions
## What is in a checkpoint?
What the stream has already processed. For Auto Loader: which files are done.
## Somebody deletes the checkpoint. What happens at the next run?
All files are loaded again, and Bronze has every row twice. Silver stays right, because of `MERGE`.
## Does streaming mean that a machine runs all day?
No. With `availableNow=True` it processes what is new, and stops.
## COPY INTO or Auto Loader?
`COPY INTO` for simple loads in SQL with some thousands of files. Auto Loader for more files, files all day, and columns that change.
