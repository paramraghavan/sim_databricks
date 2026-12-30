=== idea
### A table that never ends
Think of a table to which somebody adds rows all the time. A **stream** is a query on such a table: it runs again and again, and each time it handles only the new rows. In Spark this is called **Structured Streaming**. You write nearly the same code as for a normal table: `readStream` instead of `read`, and `writeStream` instead of `write`.

### Small batches
Spark doesn't handle each event alone. It takes what has arrived since the last time, and handles it as a small table. This is called a **micro-batch**.

| Trigger | What it does | Use it when |
|---|---|---|
| `availableNow=True` | Handles all that is new, and stops | Every hour or every day is enough. This is the usual choice |
| `processingTime="1 minute"` | Begins a new batch every minute, all day | People act on the data within minutes |

Streaming doesn't have to mean "at once". For most teams, its best part is the memory: it knows what it has done.

### The checkpoint is a bookmark
The checkpoint folder says how far the stream has read. If the stream stops, it goes on from there. Each stream needs its own.

### Late events and the watermark
A phone sends an event at 10:00, but it was in a tunnel, and the event arrives at 10:04. To which block does it belong? To the block of 10:00, because the time **of the event** counts.

But how long should Spark wait for such late events? It can't keep every block in memory for ever. The **watermark** is your answer: "wait 30 seconds, and then the block is finished". A longer watermark finds more late events, and needs more memory.

### Merge a stream
A stream can add rows to a table by itself. To **update** rows, you use `foreachBatch`. It gives you each small batch as a normal DataFrame, and you do your `MERGE` with it. After a failure, a batch can come a second time. So the `MERGE` must be idempotent, with a check on the sequence.

### When the source changes: schema drift
Sources change. One day there is a new column, and nobody told you. This is called **schema drift**. Auto Loader notes the known columns. When it finds a new one, it saves it and stops once, on purpose. The next start works, with the new column. In a job, one retry does this for you.

Not every change is a new column:

| What changed at the source | What to do |
|---|---|
| A new column | Agree to it on purpose, then allow it. Old rows have `NULL`, and that is honest |
| A column is gone | Keep it in your table. New rows have `NULL`, and old reports still work |
| A column has a new name | For Spark, this is one column less and one more. Map the new name to the old one |
| A new type, such as text instead of a number | Don't let it happen silently. Cast with `try_cast`, and put bad rows aside |
=== steps
## Make the places
Do: Click **Open the notebook**, and run the first code cell.
Happens: A schema, a volume, and an empty table.
Where: **Catalog**, `workspace`, `stream_lab`. You see the volume `files` and the table `orders`.
Why: The volume holds the files and the checkpoints.
## Watch a stream for 15 seconds
Do: Run the next cell, and wait.
Happens: Two or three blocks of 10 seconds. A full block has about 100 rows. The first and the last are shorter.
Why: The source `rate` is made for tests. It produces 10 rows each second. The stream didn't start exactly at the beginning of a block.
## A file arrives
Do: Run the next cell.
Happens: A small CSV file is written. It has order 101 twice, with 100 and with 120.
Where: **Catalog**, `workspace`, `stream_lab`, `files`, in the folder `in`.
Why: The second row is a correction, with a higher `seq`.
## Merge the new rows
Do: Run the next cell. Then run it again.
Happens: Order 101 with 120, and order 102 with 80. The second run changes nothing.
Why: The first time, `upsert` got one batch with three rows. The second time, there was no new file, so `upsert` wasn't even called.
## Load with Auto Loader
Do: Run the next two cells.
Happens: One order, and an additional column `_rescued_data`.
Why: Auto Loader puts everything into this column that doesn't fit, so nothing is lost. Here it is empty.
## The source adds a column
Do: Run the next cell. **It fails, and that is right.**
Happens: The error `UNKNOWN_FIELD_EXCEPTION`. The new file has the column `country`.
Why: Auto Loader has already saved the new column. It stops, so that somebody notices.
## Run the load again
Do: Run the last cell.
Happens: Two orders. Order 102 has the country `US`, and the older one has `NULL`.
Why: The restart uses the new list of columns, and `mergeSchema` lets the table grow.
=== code
## F.window("timestamp", "10 seconds")
Puts each event into a block of 10 seconds. Then you group by the block, as by any other column. For hours you write `"1 hour"`.
## outputMode("update")

| Mode | Writes in each batch |
|---|---|
| `append` | Only rows that are finished. The usual mode for tables |
| `update` | Rows that have changed |
| `complete` | The whole result, again and again |
## def upsert(batch, batch_id)
Spark calls this function for each batch. `batch` is a normal DataFrame. First, `row_number` keeps the newest row for each order. Then comes the `MERGE` that you know. The condition `s.seq > t.seq` makes it safe to run twice.
## _rescued_data
A column that Auto Loader adds. If a value has the wrong type, or a column is unexpected, you find it there as JSON.
=== try
## Send a late correction
Add a cell at the end of the notebook:
```python
dbutils.fs.put("/Volumes/workspace/stream_lab/files/in/day2.csv",
"""order_id,amount,seq
101,90,1
103,60,1
""", True)
```
Run it, and then run the cell with `upsert` again. Order 103 is new. Order 101 still has 120, because the late row has a lower `seq`.
## Look at the bookmark
```python
display(dbutils.fs.ls("/Volumes/workspace/stream_lab/files/_state"))
```
The folders `offsets` and `commits` say which batches were begun, and which are finished.
=== questions
## What does availableNow=True do?
It handles everything that is new, and then stops.
## What is a watermark?
How long the stream waits for late events, before a block is finished.
## Why must the MERGE in foreachBatch be idempotent?
After a failure, the same batch can come again.
## Auto Loader stops because of a new column. What do you do?
Look whether the column is right. Then start it again. In a job, one retry is enough.
