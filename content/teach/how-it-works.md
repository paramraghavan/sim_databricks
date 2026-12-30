=== idea
### From 1,000 feet
Databricks is a website in front of many computers in the cloud. This simulator is a website in front of **one** computer: yours. The page looks similar, and the engine below it is the same open-source engine, Spark with Delta Lake. The parts between them are rebuilt, and small.

![Block diagram. On your computer, from top to bottom: the browser, the web server, the tools (SQL editor, notebooks, pipelines, jobs), the translator, Spark with Delta Lake, and the folder data. On the right, the same part in Databricks: the website, the control plane, the same tools, Unity Catalog, compute, and cloud storage.](/static/img/parts.svg)

Read it like a kitchen. The browser is the table where you order. The web server is the waiter. The translator checks the order, and writes it in the words of the kitchen. Spark cooks. The folder `data` is the pantry.

### What happens when you press Run
![Seven steps: you press Run, the simulator looks for commands that Spark does not know, finds the tables, checks the rights, changes the names, lets Spark do the work, and changes the names back. The example is SELECT * FROM shop.silver.orders.](/static/img/press-run.svg)

Steps 2 to 5 are the **translator**. It exists for one reason: open-source Spark on one computer doesn't know catalogs, volumes, or rights. In Databricks, Unity Catalog does this work.

### The same in a notebook, a pipeline, and a job
All of them end in the same seven steps. Only the beginning is different.

| You start | What it adds |
|---|---|
| **A notebook** | Keeps your variables between two cells. This memory is called a **session** |
| **A pipeline** | Reads all of the code first, finds the order of the tables, and remembers which rows it has read |
| **A job** | Starts notebooks, queries, or pipelines at a set time, in the right order, and tries again after an error |

### Real, rebuilt, or missing

| Part | In the simulator |
|---|---|
| Spark SQL, PySpark, Delta tables, streams | **Real.** The same open-source programs |
| Catalogs, volumes, rights, pipelines, jobs, dashboards | **Rebuilt**, with the options that you need most |
| Many computers, cloud storage, sign-in, cost | **Missing.** So speed and price here tell you nothing about a real cluster |
=== steps
## Make a table, and find its folder
Do: Click **Open the notebook**. Click in the first code cell, and press Shift+Enter. Do the same in the second cell.
Happens: The first cell makes a table with two orders. The second prints a folder on your own computer, and the files in it. The catalog and the schema are one name there: `workspace__inside_lab.db`.
Where: The table is on the page **Catalog**, `workspace`, `inside_lab`, `orders`. Its files are in the folder that the cell prints.
Why: This is the bottom of the picture. A table is a folder with files. In Databricks the folder is in cloud storage, and otherwise it looks the same.
## Look at the diary of the table
Do: Run the third cell.
Happens: You see the last entry of the log: which file was added, and how many rows it has.
Why: This is the part that Delta Lake adds. Without the log, the folder is only a pile of files.
## Watch the translator at work
Do: Run the fourth cell.
Happens: Two lines. The first is the query that you write, with `workspace.inside_lab.orders`. The second is the query that Spark receives, with `workspace__inside_lab.orders`.
Why: This is step 5 in the second picture. You never have to write the second form. This cell looks behind the curtain. It works only in this simulator, and not in Databricks.
## See a command that Spark doesn't know
Do: Run the last cell.
Happens: `CREATE VOLUME` works, and a real folder appears. Spark has no volumes. The translator made it.
Where: **Catalog**, `workspace`, `inside_lab`, `my_files`.
Why: This is step 2 in the second picture.
## See the work of Spark
Do: Click **Compute** in the menu. At **Spark UI**, click the link.
Happens: A new tab opens. It is a page of Spark itself, with the work that it has done.
Why: Databricks shows the same page for a cluster. You need it when a query is slow. The lesson **Read a plan** goes on from here.
=== code
## DESCRIBE DETAIL
Facts about a Delta table: its folder, the number of files, and its size. It works the same in Databricks.
## _delta_log
The folder with the log of the table. Each change adds one numbered JSON file.
## engine.what_spark_receives(query)
A function of the simulator, from the file `lab/engine.py`. It asks the translator, and shows its answer. If you like to read code, that file is the place to begin. The file `IMPLEMENTATION.md` explains the other files.
=== try
## Delete nothing, and look in the folder
Open the folder `data` in the Finder, inside the folder of the simulator. You see `warehouse`, `volumes`, and `state`. Look, but don't change anything there: the log of a table must fit its files.
## Give the translator another query
Change the text in the fourth cell, for example to
```sql
SELECT 'workspace.inside_lab.orders' AS only_text FROM workspace.inside_lab.orders
```
The name in quotes doesn't change, because it is text. The other one does.
=== questions
## Name the parts between the browser and the files.
The web server receives the click. The translator checks the rights, and changes the names. Spark calculates. Delta Lake keeps the log, so that a folder of files is a safe table.
## Which part of the simulator is the real thing, and which is rebuilt?
Spark, PySpark, and Delta Lake are real. Catalogs, volumes, rights, pipelines, jobs, and dashboards are rebuilt.
## What is in the place of the folder data in Databricks?
Cloud storage, such as S3. The compute is separate from it, so you can switch the computers off, and the tables stay.
## Why can't you measure speed here?
Everything runs on one computer. On a cluster, the data also moves over the network between many computers, and that is often the slowest part.
