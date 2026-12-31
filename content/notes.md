=== workspace
### Workspace: your code
![The page Workspace has notebooks. Tables are not here](/static/img/n-workspace.svg)
Here are your **notebooks**, and nothing else. Tables and files are on the page [Catalog](#/catalog), also those in the catalog that is named `workspace`.

**You know:** a folder with `.py` and `.sql` files.

**In Databricks** there are also your personal folder, folders of your team, and Git folders.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| The notebooks and folders of your whole team | Only your notebooks. A lesson copies its notebook here when you open it |

The notebooks are saved in one file on this computer:
@folder notebooks

Practise it: [Lesson 1](#/learn/first-query)

**Read more:** [Tutorial: the left menu](/sim-bricks-tutorial.html#menu), [Databricks: workspace browser](https://docs.databricks.com/aws/en/workspace/workspace-browser)
=== nb
### A notebook
![Three cells share one session. The variable from cell 1 is known in cell 2](/static/img/n-nb.svg)
- **Shift+Enter** runs a cell, and goes to the next one.
- `%sql`, `%python`, or `%md` in the first line changes the language of the cell.
- `spark` is ready. You don't create it.
- `display(df)` shows a table that you can sort and turn into a chart.

**Strange result?** Click **Clear and restart**, and run all cells from the top. An old variable is the usual reason.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Runs on compute that you choose | Runs on the Spark of this computer. Only SQL and Python work |

The code and the results are saved in one file on this computer:
@folder notebooks

Practise it: [Lesson 1](#/learn/first-query)

**Read more:** [Tutorial: lesson 1](/sim-bricks-tutorial.html#first-query), [Databricks: notebooks](https://docs.databricks.com/aws/en/notebooks/)
=== catalog
### Catalog: your data
![Catalog, then schema, then table or volume](/static/img/n-catalog.svg)
- `workspace` is yours. `samples` is practice data that you can only read.
- **History** shows each change of a table. **Permissions** shows who may read it. **Lineage** shows where its data comes from.

**You know:** the Hive metastore. A schema is a database.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Tables and volumes are folders in cloud storage. The catalog `samples` is there, too | They are folders on this computer. The rows in `samples` are invented |

The files of the tables:
@folder tables

Practise it: [Lesson 2](#/learn/places), [Lesson 9](#/learn/delta-versions), [Lesson 13](#/learn/uc9)

**Read more:** [Tutorial: find your data](/sim-bricks-tutorial.html#places), [Databricks: Catalog Explorer](https://docs.databricks.com/aws/en/catalog-explorer/), [Databricks: volumes](https://docs.databricks.com/aws/en/volumes/)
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

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| You start clusters and warehouses, and pay for them | One Spark on this computer. It costs nothing. **Practice secrets** is only here: real secrets are never typed on this page |

Everything that the simulator saves:
@folder data

Practise it: [Lesson 3](#/learn/compute)

**Read more:** [Tutorial: choose compute](/sim-bricks-tutorial.html#compute), [How the simulator works](#/learn/how-it-works), [Databricks: compute](https://docs.databricks.com/aws/en/compute/)
=== sql
### SQL editor: ask a question
![A question goes to the SQL warehouse, which reads the tables and gives rows](/static/img/n-sql.svg)
For SQL without a notebook. In Databricks it runs on a **SQL warehouse**.

- **Cmd+Enter** or **Ctrl+Enter** runs the query. If you select a part, only this part runs.
- Click a table on the left to put its full name in the query.
- `:city` in the query makes an input field for a value.

**Notebook or SQL editor?** Take the editor for a question. Take a notebook for work with several steps, or with Python.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Runs on a SQL warehouse | Runs on the Spark of this computer. The SQL is the same for most work |

Queries that you **Save** are in this file. After a `CREATE`, a link below the result shows the new table or volume in Catalog.
@folder queries

Practise it: [Lesson 5](#/learn/uc2), [Lesson 6](#/learn/uc3)

**Read more:** [Tutorial: SQL editor](/sim-bricks-tutorial.html#sql-editor), [What the simulator can't do](/sim-bricks-tutorial.html#limits), [Databricks: SQL editor](https://docs.databricks.com/aws/en/sql/user/sql-editor/)
=== dashboards
### Dashboards: show the answer
![You edit the draft. After Publish, other people see it](/static/img/n-dashboards.svg)
A page with charts for people who don't write SQL. Each chart belongs to a query.

- Read from a small **Gold** table, and keep the query short.

**You know:** Power BI or Tableau. They can read the same Gold tables.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Readers get a link, and you choose who may open it | **Publish** only makes the page for readers. Nothing is sent, and nothing leaves this computer |

**Good to know:** each chart runs its query again when you open the page. So you see these queries in [Query history](#/history), too. The dashboards are saved here:
@folder dashboards

Practise it: [Lesson 10](#/learn/uc4)

**Read more:** [Tutorial: lesson 10](/sim-bricks-tutorial.html#uc4), [Databricks: dashboards](https://docs.databricks.com/aws/en/dashboards/)
=== history
### Query history: what has run
![Four queries with bars for their time. One is slow, and one has failed](/static/img/n-history.svg)
Each query, who asked, how long it took, and the error if it failed.

**Come here when**
- somebody says that it is slow: look at the time, and at the rows
- a query failed, and you want to read the error again
- you want to know who has used something

**"I didn't write these queries!"** You don't have to type a query to see it here. Look at the column **From**:

| From | What ran it |
|---|---|
| **SQL editor**, **Query** | Somebody clicked **Run** |
| **Lesson button** | **Put it there for me** made the schema and the volume for a practice file |
| **Dashboard** | A chart got its numbers. This happens each time the page opens |
| **Notebook**, **Job** | It ran a SQL cell or a query |
| **Ingest data** | You made a volume or a table there |

A **failed** line changes nothing. Most often, a table wasn't there yet. Click the line to see which lesson makes it.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Shows what ran on SQL warehouses, and on serverless compute. Keeps it for 30 days. You see your own queries, or more if you have the right to | Shows the SQL of every page and of everybody, but not `spark.sql()` in Python, and not the tables of a pipeline. Keeps the last 300 statements |

The list is saved in this file on your computer:
@folder history

Practise it: [Lesson 3](#/learn/compute). More: [Look around](#/learn/look-around)

**Read more:** [Tutorial: the left menu](/sim-bricks-tutorial.html#menu), [Databricks: query history](https://docs.databricks.com/aws/en/sql/user/queries/query-history)
=== ingest
### Ingest data: bring a file in
![A file goes into a volume, and a query makes a table from it](/static/img/n-ingest.svg)
Your code can't see your laptop. So upload the file into a **volume** first. Then a query reads it into a table.

- For one file: upload it here.
- For files that come every day: `COPY INTO`, or Auto Loader. They remember what is loaded.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Click **New**, **Add or upload data**, and then **Upload files to a volume**. The file goes to cloud storage | You upload on this page. The file goes into a folder on this computer |

**Where is my volume?** The box on this page shows it. All volumes are here, as catalog, schema, volume:
@folder volumes

Practise it: [Lesson 4](#/learn/uc1), [Lesson 5](#/learn/uc2)

**Read more:** [Lesson 2: what a volume is](#/learn/places), [Tutorial: lesson 4](/sim-bricks-tutorial.html#uc1), [Databricks: files in volumes](https://docs.databricks.com/aws/en/ingestion/file-upload/upload-data), [Databricks: a table from a file](https://docs.databricks.com/aws/en/ingestion/create-or-modify-table)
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

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Lakeflow pipelines. They run on their own compute, and can run all the time | The same code, on the Spark of this computer, and only when you or a job starts it |

A pipeline remembers which files it has read. This memory, the **checkpoint**, is in this folder. It is there after the first run:
@folder checkpoints

Practise it: [Lesson 12](#/learn/uc6)

**Read more:** [Tutorial: lesson 12](/sim-bricks-tutorial.html#uc6), [Databricks: pipelines](https://docs.databricks.com/aws/en/ldp/)
=== jobs
### Jobs: start it at a set time
![At a set time, a job starts one task after the other](/static/img/n-jobs.svg)
A job runs notebooks, queries, and pipelines, in the right order.

- A **task** is one step. **Runs after** sets the order.
- A **run** is one execution. Open it to see each result and each error.

**You know:** a DAG in Airflow, or cron.

**Pipeline or job?** A pipeline builds tables. A job says when. A job can start a pipeline.

### Real Databricks, or only here?
| In Databricks | Here, in sim_bricks |
|---|---|
| Lakeflow Jobs. They run at night, also when your laptop is off, and send emails | They run **only while the simulator runs** on this computer. No email is sent. The run page shows its text |

The jobs and their runs are saved here:
@folder jobs

Practise it: [Lesson 11](#/learn/uc5)

**Read more:** [Tutorial: lesson 11](/sim-bricks-tutorial.html#uc5), [Databricks: jobs](https://docs.databricks.com/aws/en/jobs/)
