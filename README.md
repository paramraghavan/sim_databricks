# sim_bricks

A small stand-in for the Databricks workspace, for teaching and training. It runs on one computer, with small data, and needs no account and no cloud. It isn't a Databricks product.

## Who it is for

sim_bricks teaches developers Databricks: its ideas, the most common tasks, and good habits for work. You need no Databricks account, and after the first start no internet. It covers the small part of Databricks that people use most of the time (the 80/20 rule), and not every feature.

- **New to Databricks?** Follow the lessons in order. Each one explains the idea before you do it.
- **You know Databricks already?** Go to the lesson that you need, or use the lesson *Refresher* before an interview.

## Start

You need Java 17 or 21, and Python 3.10 to 3.13.

```
./run.sh
```

Open http://localhost:8050. The first start downloads PySpark and Delta Lake (about 500 MB), so it needs the internet once. Later starts take about 15 seconds. Press Ctrl+C to stop.

| Setting | What it does | Normal value |
|---|---|---|
| `PORT` | Address of the page | 8050 |
| `LAB_DATA_DIR` | Where tables, files, and notebooks are kept | `data/` |
| `LAB_MEMORY` | Memory for Spark | 2g |
| `LAB_TIMEZONE` | Time zone for timestamps in SQL | UTC |

To begin again with an empty lab, stop it and delete the `data` folder.

You can rename or move the project folder: stop the lab, move it, and start it again. Your tables come along.

## What is in it

| Page | What you practise |
|---|---|
| Learn | A training guide with 46 lessons. Each one explains the idea, walks you through the steps, reads the code with you, and gives you experiments and questions. Most have a button that checks your tables |
| Workspace | Notebooks with Python, `%sql`, `%md`, `%run`, widgets, `display`, and `dbutils` |
| Catalog | Three-part names, history, lineage, permissions, and volumes |
| SQL editor, Dashboards, Query history | Queries, parameters, charts, and what ran before |
| Ingest data | Upload to a volume, and make a table from a file |
| Pipelines | Streaming tables, materialized views, AUTO CDC, and expectations, in SQL or Python |
| Jobs | Tasks in order, retries, schedules, file triggers, parameters, and Repair run |
| Run as | Who is asking? Switch to an analyst or a builder, to see permissions and masks work. The lesson **Run as** explains it |
| How it works | In the toolbar: block diagrams of the simulator, and what happens when you press Run |

## How it works

To be led through the app click by click, open [sim-bricks-tutorial.html](sim-bricks-tutorial.html) in your browser. It also has a short video with a voice for each of the 46 lessons. For the design in more detail, see [IMPLEMENTATION.md](IMPLEMENTATION.md).

The idea comes from the article *The Local Lakehouse*: everything in one process, open table files on a local disk, and Bronze, Silver, and Gold layers. The article uses DuckDB and DuckLake. This lab uses Spark 4.0.1 and Delta Lake 4.0.0, because the notes use PySpark, MERGE, RESTORE, and streaming.

```
browser (HTML, JavaScript) > app.py (Flask) > lab/engine.py   names, SQL, permissions
                                              lab/kernel.py    notebook cells
                                              lab/pipelines.py declarative pipelines
                                              lab/jobs.py      tasks and schedules
                                              lab/patches.py   Auto Loader, volumes, and names in PySpark
                                              > Spark + Delta > data/
```

## Where it differs from Databricks

- **Real:** Spark SQL, PySpark, Delta tables, MERGE, time travel, constraints, clone, and Structured Streaming.
- **Rebuilt for the lab:** catalogs, volumes, COPY INTO, `read_files`, Auto Loader, GRANT, masks, row filters, lineage, pipelines, jobs, dashboards, and a few system tables. They follow the documented behavior for the cases in the lessons, not for every option.
- **Permissions are for teaching.** They cover SQL and table names in Python. Python code can still read the files directly.
- **AUTO CDC** keeps all events in a hidden table and works out the result again when something new arrives. Late events come out right, but it isn't made for large data.
- **Auto Loader** reads CSV columns by position, so new columns must come last.
- **Not there:** `QUALIFY`, key constraints, `BEGIN ATOMIC`, temporary tables, `UNDROP`, external volumes and S3, cost tables, bundles, serving, and machine learning. The first four give a hint with what to write instead.
- The taxi and TPC-H samples are invented.

The lab runs any code that you type, like a notebook does. So it listens only on this computer, and refuses requests from other sites. Don't put it on a server.

## Test

```
LAB_DATA_DIR=/tmp/lab-test PORT=8051 .venv/bin/python app.py
.venv/bin/python tests/test_lessons.py http://localhost:8051
```

This does every lesson in an empty lab, and compares the results with the numbers in the notes.
