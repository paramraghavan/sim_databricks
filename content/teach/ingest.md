=== idea
### Move everything once, then only the changes
Think of moving house. You move the boxes once. After that, only new letters arrive, and you don't move the boxes again. The first load copies everything (**full load**). After that, you bring only what changed (**incremental load**).

### ETL or ELT?
The letters mean extract, transform, load. **ETL** cleans first, and then loads. **ELT** loads first, and cleans afterwards. Medallion is ELT: `abc` goes into Bronze, and Silver decides what to do with it. If your rule was wrong, you still have the original.

### Where is the data now?

| Where is the data? | Begin with |
|---|---|
| Files that keep arriving in cloud storage | **Auto Loader** |
| An application, such as Salesforce | A managed connector of **Lakeflow Connect** |
| A company database, such as SQL Server or PostgreSQL | A managed connector of **Lakeflow Connect** |
| A message system, such as Kafka | **Structured Streaming**, or a streaming table |
| A web service without a connector | A small Python task. Save the answers as files, and then use Auto Loader |
| A small list that hardly changes | Replace all of it |
| Another Databricks table | Nothing to load. Read it by its name |

The rule behind this table: begin with the tool that does the most for you.

### Auto Loader, COPY INTO, or read_files?

| Tool | Remembers the files? | Use it when |
|---|---|---|
| `read_files` | No | You want to look at files once |
| `COPY INTO` | Yes | SQL only, and not many files |
| **Auto Loader** | Yes, in a checkpoint | Many files, or columns that change. The usual choice |

### Copy it, or query it where it is?
You don't always have to load. **Lakehouse Federation** sends your query to the other database. **OpenSharing** (once Delta Sharing) reads a table that another company shares with you.

| Choose | When | Careful |
|---|---|---|
| **Copy it** | Many people read it, or you need the history | It is as new as the last load |
| **Query it there** | You try something, or need a few rows | Each query is work for the other database. Ask its owner |

### How do you find the changes in a database?

| Question | Query-based: "what is newer than last time?" | Log-based: read the change log of the database (**CDC**) |
|---|---|---|
| A new row | Found | Found |
| A changed row | Found, if `updated_at` changes too | Found |
| A **deleted** row | Missed. There is no row left | Found |
| Changed twice between two runs | Only the last value | Both |
| What do you need? | A column such as `updated_at` | Rights and setup in the database |

Query-based is easier. Choose log-based when you must see every delete. The steps below show why.

### JDBC: when there is no connector
Spark can read a database directly:

```
spark.read.format("jdbc")
  .option("url", "jdbc:postgresql://host:5432/shop")
  .option("dbtable", "public.orders")
  .option("user", "reader").option("password", dbutils.secrets.get("shop", "pg"))
  .option("partitionColumn", "order_id")
  .option("lowerBound", 1).option("upperBound", 10000000)
  .option("numPartitions", 16)
  .load()
```

Without the last three lines, **one** task reads the whole table. With them, 16 tasks each read a part of the IDs. That is also 16 connections, so tell the people who own the database.

### Ask before you build
Who owns the database? Can Databricks reach it over the network? (This often takes the longest.) What is the key of each table? Does `updated_at` really change with every update? Are rows ever deleted? Is there personal data in it?
=== steps
## Make the source and the first copy
Do: Click **Open the notebook**, and run the first code cell. `source` plays the database of the shop.
Happens: The source and your copy both have the orders 101 and 102.
Where: **Catalog**, `workspace`, `ingest_lab`: `source` and `my_copy`.
Why: This is the full load. You do it once.
## The source changes
Do: Run the next cell.
Happens: 101 has a new price, 102 is deleted, and 103 is new.
Why: These are the three things that can happen to a row.
## Ask for what is newer
Do: Run the next cell. It takes the rows whose `updated_at` is newer than the newest one in your copy, and merges them.
Happens: Your copy has 101 with 120, 103, and **still 102**.
Why: The source can't send a row that isn't there. This is the weak point of the query-based way. Your report now counts a deleted order.
## Read the change log
Do: Run the next cell.
Happens: A list of changes: `update_preimage`, `update_postimage`, `delete`, and `insert`.
Why: Here the source is a Delta table with the change data feed switched on. PostgreSQL and SQL Server have a log like this too, and log-based connectors read it.
## Apply the changes, with the delete
Do: Run the last cell.
Happens: Your copy now has 101 and 103, like the source.
Why: `WHEN MATCHED AND ... = 'delete' THEN DELETE` removes the row. In a pipeline, `AUTO CDC` does all of this for you.
=== code
## The high-water mark
`SELECT max(updated_at) FROM my_copy` says how far you have come. The next load begins there. Save it only after the write has worked. Otherwise a failed load leaves a hole.
## delta.enableChangeDataFeed
A setting of a Delta table. From then on, the table also notes each changed row.
## table_changes('...', 1)
Reads the noted changes, from version 1 on.
## row_number() ... = 1
If a row changed several times, `MERGE` needs only its newest change. Two rows for one key would stop it with an error.
=== try
## Find lost deletes by comparing the keys
```sql
INSERT INTO workspace.ingest_lab.my_copy VALUES (102, 80, TIMESTAMP'2026-03-01 09:00:00');
SELECT m.order_id AS only_in_my_copy
FROM workspace.ingest_lab.my_copy m
LEFT ANTI JOIN workspace.ingest_lab.source s USING (order_id);
DELETE FROM workspace.ingest_lab.my_copy WHERE order_id = 102;
```
If you have no change log, compare the keys from time to time, for example each Sunday.
## A soft delete
```sql
SELECT * FROM VALUES (102, 80, TIMESTAMP'2026-03-02 10:00:00') AS t(order_id, amount, deleted_at)
WHERE deleted_at IS NULL;
```
Many applications never delete a row. They fill a column such as `deleted_at`. Then the query-based way finds it, and your Silver table leaves it out.
=== questions
## Files arrive in S3 every hour. Which tool?
Auto Loader. It remembers which files it has read.
## The data is in Salesforce. Should you export files, and use Auto Loader?
No. Use the managed connector. An export is one more thing to look after.
## A query-based copy has more rows than the source. Why?
Rows were deleted in the source, and the copy never heard about it.
## ETL or ELT: which one is Medallion?
ELT. Bronze keeps the data as it came, and Silver cleans it.
## One analyst wants to look at yesterday's returns in PostgreSQL. Do you build a load?
No. Lakehouse Federation is enough. Copy the table when many people need it.
