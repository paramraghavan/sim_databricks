=== workspace
### Workspace: your code
![The page Workspace has notebooks. Tables are not here](/static/img/n-workspace.svg)
Here are your **notebooks**, and nothing else. Tables and files are on the page [Catalog](#/catalog), also those in the catalog that is named `workspace`.

**You know:** a folder with `.py` and `.sql` files.

**In Databricks** there are also your personal folder, folders of your team, and Git folders.

Practise it: [Lesson 1](#/learn/first-query)
=== nb
### A notebook
![Three cells share one session. The variable from cell 1 is known in cell 2](/static/img/n-nb.svg)
- **Shift+Enter** runs a cell, and goes to the next one.
- `%sql`, `%python`, or `%md` in the first line changes the language of the cell.
- `spark` is ready. You don't create it.
- `display(df)` shows a table that you can sort and turn into a chart.

**Strange result?** Click **Clear and restart**, and run all cells from the top. An old variable is the usual reason.

Practise it: [Lesson 1](#/learn/first-query)
=== catalog
### Catalog: your data
![Catalog, then schema, then table or volume](/static/img/n-catalog.svg)
- `workspace` is yours. `samples` is practice data that you can only read.
- **History** shows each change of a table. **Permissions** shows who may read it. **Lineage** shows where its data comes from.

**You know:** the Hive metastore. A schema is a database.

Practise it: [Lesson 2](#/learn/places), [Lesson 9](#/learn/delta-versions), [Lesson 13](#/learn/uc9)
=== compute
### Compute: the engine
![Compute is on or off. The tables in storage always stay](/static/img/n-compute.svg)
| Who works | Take |
|---|---|
| You, in a notebook | All-purpose, or serverless |
| A job at night | Job compute, or serverless |
| SQL and dashboards | A SQL warehouse |

**It costs money while it runs**, also when it does nothing. Set a short auto-stop.

Here you have one local Spark, and nothing to choose.

Practise it: [Lesson 3](#/learn/compute)
=== sql
### SQL editor: ask a question
![A question goes to the SQL warehouse, which reads the tables and gives rows](/static/img/n-sql.svg)
For SQL without a notebook. In Databricks it runs on a **SQL warehouse**.

- **Cmd+Enter** or **Ctrl+Enter** runs the query. If you select a part, only this part runs.
- Click a table on the left to put its full name in the query.
- `:city` in the query makes an input field for a value.

**Notebook or SQL editor?** Take the editor for a question. Take a notebook for work with several steps, or with Python.

Practise it: [Lesson 5](#/learn/uc2), [Lesson 6](#/learn/uc3)
=== dashboards
### Dashboards: show the answer
![You edit the draft. After Publish, other people see it](/static/img/n-dashboards.svg)
A page with charts for people who don't write SQL. Each chart belongs to a query.

- Read from a small **Gold** table, and keep the query short.

**You know:** Power BI or Tableau. They can read the same Gold tables.

Practise it: [Lesson 10](#/learn/uc4)
=== history
### Query history: what has run
![Four queries with bars for their time. One is slow, and one has failed](/static/img/n-history.svg)
Each query, who asked, how long it took, and the error if it failed.

**Come here when**
- somebody says that it is slow: look at the time, and at the rows
- a query failed, and you want to read the error again
- you want to know who has used something

Practise it: [Lesson 3](#/learn/compute). More: [Look around](#/learn/look-around)
=== ingest
### Ingest data: bring a file in
![A file goes into a volume, and a query makes a table from it](/static/img/n-ingest.svg)
Your code can't see your laptop. So upload the file into a **volume** first. Then a query reads it into a table.

- For one file: upload it here.
- For files that come every day: `COPY INTO`, or Auto Loader. They remember what is loaded.

Practise it: [Lesson 4](#/learn/uc1), [Lesson 5](#/learn/uc2)
=== pipelines
### Pipelines: say what, not how
![Four tables. You write what each one is, and the pipeline finds the order](/static/img/n-pipelines.svg)
| Kind of table | Use it for |
|---|---|
| **Streaming table** | Loading. Each new row is read once |
| **Materialized view** | Sums. It always fits all rows |

- **Run pipeline** reads what is new.
- **Full refresh** empties the tables, and reads everything again.

Older texts say **DLT**, or Delta Live Tables.

Practise it: [Lesson 12](#/learn/uc6)
=== jobs
### Jobs: start it at a set time
![At a set time, a job starts one task after the other](/static/img/n-jobs.svg)
A job runs notebooks, queries, and pipelines, in the right order.

- A **task** is one step. **Runs after** sets the order.
- A **run** is one execution. Open it to see each result and each error.

**You know:** a DAG in Airflow, or cron.

**Pipeline or job?** A pipeline builds tables. A job says when. A job can start a pipeline.

Practise it: [Lesson 11](#/learn/uc5)
