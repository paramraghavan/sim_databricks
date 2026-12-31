# How sim_bricks works

This note explains the design of the app at a high level, for somebody who wants to understand it or change it. To install and use it, see [README.md](README.md).

The purpose decides the design: teach developers the most used part of Databricks, without an account, and without the internet after the first start. So the app must be small, run on one computer, and explain itself.

## The idea in five sentences

1. The browser shows one page that looks like a Databricks workspace.
2. A small Flask server gives that page its data, and starts the work.
3. The work itself is done by a real local Spark with real Delta tables.
4. Between the two, a thin layer translates Databricks names and commands into ones that open-source Spark understands.
5. Everything is saved in one folder, `data/`.

![The parts, from the browser down to the files, and the same parts in Databricks](static/img/parts.svg)

Learners see this picture in the app: **How it works** in the toolbar opens the lesson `how-it-works`.

The same with the names of the files:

```mermaid
flowchart LR
  B["Browser<br>static/app.js"] -->|"JSON over HTTP"| F["Flask<br>app.py"]
  F --> K["Notebooks<br>lab/kernel.py"]
  F --> P["Pipelines<br>lab/pipelines.py"]
  F --> J["Jobs and schedules<br>lab/jobs.py"]
  J --> K
  J --> P
  F --> E["Engine: names, SQL, permissions<br>lab/engine.py"]
  K --> E
  P --> E
  E --> S["Spark 4.0.1 + Delta 4.0.0<br>in the same process"]
  S --> D[("data/<br>tables, files, state")]
```

## The files

| File | What it does |
|---|---|
| `run.sh` | Finds Java and Python, makes `.venv`, installs the packages, and starts the app |
| `app.py` | The web server: one route for each action of the page, the lessons, and the start of Spark |
| `lab/engine.py` | The heart: starts Spark, translates SQL, checks permissions, notes lineage, and handles commands that exist only on Databricks |
| `lab/names.py` | Splits SQL into words, and finds the table names in it |
| `lab/patches.py` | Makes the PySpark functions accept three-part names, volume paths, and Auto Loader |
| `lab/kernel.py` | Runs notebook cells: Python, `%sql`, `%run`, widgets, `display`, and `dbutils` |
| `lab/pipelines.py` | Runs declarative pipelines: order, new rows only, expectations, and AUTO CDC |
| `lab/jobs.py` | Runs the tasks of a job in order, with retries, schedules, file triggers, and repair |
| `lab/store.py` | Saves notebooks, jobs, grants, and the rest as JSON files |
| `sim-bricks-tutorial.html`, `sim-bricks-tutorial/` | The tutorial with pictures, and a video for each lesson. It isn't part of the app, and the app doesn't need it |
| `lab/explain.py` | Says where a volume or a table is on the computer, who made it, why a statement ran, and which lesson makes a missing table |
| `lab/search.py`, `content/words.npz` | The search. It compares the meaning of your question with each part of each lesson |
| `content/lessons.json` | The 46 lessons: title, code, practice files, and checks. The 14 with a number `n` are the main path |
| `content/notes.md` | The notes on the right side, one part for each page. A line such as `@folder volumes` becomes the real folder, with the buttons **Copy path** and **Show folder** |
| `content/teach/<lesson id>.md` | The text of each lesson |
| `static/`, `templates/` | The page: plain JavaScript and CSS. CodeMirror is the code editor. `static/img/` has the block diagrams |
| `tests/test_lessons.py` | Does every lesson through the web server, and compares the numbers |

## What happens when you press Run

Example: `SELECT * FROM shop.silver.orders`

![Seven steps from the click to the result](static/img/press-run.svg)

The same in more detail:

1. The page sends the text to Flask, with the name in **Run as**.
2. The engine first looks for a command that Spark doesn't have, such as `COPY INTO` or `GRANT`. Each of these has its own Python function, with `@handles(...)` above it.
3. For everything else, the engine splits the text into words, and finds the table names. It doesn't change text inside quotes or comments.
4. It checks the permissions of the user on each table, and notes the lineage.
5. It replaces the names. Local Spark knows two-part names only, so `shop.silver.orders` becomes `shop__silver.orders`. A path such as `/Volumes/shop/bronze/landing` becomes a folder in `data/volumes`.
6. If a column has a mask, the table is replaced by a temporary view that applies the mask.
7. Spark runs the statement. In results and errors, the names are changed back, so you see only the names that you typed.

PySpark code takes the same way. `patches.py` wraps `spark.sql`, `spark.table`, the readers and writers, and `DeltaTable`, and they call the engine.

## How the main parts work

| Part | How it is built |
|---|---|
| **Catalogs** | A list in `data/state/catalog.json`, plus Spark schemas with the name `catalog__schema` |
| **Volumes** | Folders in `data/volumes/catalog/schema/volume` |
| **COPY INTO** | A list of loaded files for each table. A second run skips them |
| **Auto Loader** | Spark's own file stream, plus a saved list of columns. When a new column appears, it stops once, as on Databricks |
| **Permissions** | A list of grants, checked before each statement. The people and groups are fixed in the code |
| **Notebooks** | Each notebook has its own Python variables and its own Spark session. Cells run in a thread, so the page can show progress and stop them |
| **Pipelines** | The code declares the tables. A table that reads another one is built after it. Streaming tables keep a checkpoint and read only new rows. Materialized views are built again each time |
| **AUTO CDC** | Keeps all events in a hidden table, and works out the newest state, or the history, from all of them. So late events come out right |
| **Jobs** | One thread for each run. Another thread looks every 5 seconds for schedules that are due and for new files |
| **Query history** | `data/state/query_history.json` keeps the last 300 statements, with the kind and the name of the place that ran them. `explain.py` makes a sentence and a link from these |
| **Show folder** | Opens Finder, or the file manager, with a folder inside `data`. It works only in a browser on the same computer |
| **Dashboards** | Saved SQL and a chart type. The browser draws the charts |
| **Search** | `words.npz` (3 MB) has 128 numbers for each of 27,571 pieces of words, calculated once with the language model all-MiniLM-L6-v2 (Apache License 2.0). A text is the average of its words, so texts with a similar meaning get similar numbers. A normal keyword score is added. It needs no internet and no extra package. A new or changed lesson is found after the next start |

## Where things are saved

| In `data/` | What it is |
|---|---|
| `warehouse/` | The Delta tables: Parquet files and `_delta_log` |
| `volumes/` | Files that you upload or write |
| `metastore/` | Spark's list of schemas and tables (a small Derby database) |
| `pipelines/` | Checkpoints of the pipelines |
| `state/` | JSON files: notebooks, queries, jobs and runs, dashboards, grants, lineage, history, secrets |

The Derby database accepts only one program at a time. So two copies of the app need two data folders (`LAB_DATA_DIR`).

## Decisions, and the reasons

- **Spark and Delta, not DuckDB and DuckLake.** The [article](https://developyr.substack.com/p/the-local-lakehouse-how-i-built-a) behind the idea uses DuckDB. The training notes need PySpark, `MERGE`, `RESTORE`, and streaming, so the app uses the same engine as Databricks. The price is a slower start and the need for Java.
- **Translate the names, and don't build an own SQL engine.** Nearly all of the SQL goes to Spark unchanged. So results and most error messages are the real ones.
- **One process, no database server, no build step.** You can read all of the code, and start it with one command.
- **Your network, with a code.** The app runs any code that it gets. On this computer it needs no login. Another computer must send an access code once (`data/state/access_code.txt`), and then has a cookie. The app also refuses foreign host names, checks the origin of each request, and wants a special header for each change. `LAB_HOST=127.0.0.1` closes it to other computers. The traffic isn't encrypted. Don't put it on a server.

## Your network

When the simulator starts, the terminal shows a second address: `From another computer: http://192.168.1.20:8050/?code=...`. The browser of the other computer remembers the code.

- A Mac may ask whether Python may accept incoming connections. Click **Allow**.
- The people who have the address share your notebooks and tables, and can run code on your computer.
- The connection isn't encrypted (http). Don't use it in a public network, such as a café.
- The Spark UI stays on your own computer.
- To allow only this computer, start with `LAB_HOST=127.0.0.1 ./run.sh`. To get a new code, delete `data/state/access_code.txt`, and start again.

## Settings

| Setting | What it does | Normal value |
|---|---|---|
| `PORT` | Address of the page | 8050 |
| `LAB_HOST` | Which computers may connect | 0.0.0.0, all in your network |
| `LAB_DATA_DIR` | Where tables, files, and notebooks are kept | `data/` |
| `LAB_CORES`, `LAB_MEMORY` | Cores and memory for Spark | 4, 2g |
| `LAB_TIMEZONE` | Time zone for timestamps in SQL | UTC |

You can rename or move the project folder. Stop the simulator, move it, and start it again. Your tables come along.

## Real or rebuilt

- **Real:** Spark SQL, PySpark, Delta tables, MERGE, time travel, constraints, clone, and Structured Streaming.
- **Rebuilt:** catalogs, volumes, COPY INTO, `read_files`, Auto Loader, GRANT, masks, row filters, lineage, pipelines, jobs, dashboards, and a few system tables. They follow the documented behavior for the cases in the lessons, not for every option.
- **Not there:** `QUALIFY`, key constraints, `BEGIN ATOMIC`, temporary tables, `UNDROP`, external volumes and S3, cost tables, bundles, serving, and machine learning. The first four give a hint with what to write instead.
- The taxi and TPC-H samples are invented.

## Known limits

- Permissions work in SQL and for table names in Python. Python code can still read the files directly.
- AUTO CDC works out everything again on each run that has new events. That is fine for small data only.
- Auto Loader reads CSV columns by position. New columns must come last.
- Secrets are saved as plain text.
- Everything shares one Spark, with 4 cores and 2 GB by default (`LAB_CORES`, `LAB_MEMORY`).


## How to change it

[customize_sim_bricks.md](customize_sim_bricks.md) shows the usual changes step by step: samples, practice files, texts, a new lesson, and people. This table is for the code.

| You want to | Do this |
|---|---|
| Add a lesson | Add an entry to `content/lessons.json`. Copy a small one, such as `uc2`. Put its text into `content/teach/<id>.md`, with the parts `=== idea`, `=== steps`, `=== code`, `=== try`, and `=== questions`. A lesson of the main path also has `=== known` (what the reader knows, and what is new) and `=== more` (background that stays closed). Keep its idea short, below 300 words. Each step starts with `## ` and has the lines `Do:`, `Happens:`, `Where:` (if it creates something), and `Why:`. `needs` names what an earlier lesson must have made; the page shows it in the box "Before you start". A check is a SQL query and the rows that it must return |
| Add a SQL command | Write a function in `lab/engine.py` with `@handles(r"...")` above it |
| Add a hint for something that isn't supported | Add a line to `HINTS` in `lab/engine.py` |
| Add a person or a group for **Run as** | Change `PEOPLE` in `lab/engine.py`. Jobs, pipelines, and the checks of the lessons always run as the owner |
| Add a page | Write a function in `static/app.js`, and add it to `NAV`. Add its notes to `content/notes.md` |

After a change, test it in an empty data folder:

```
LAB_DATA_DIR=/tmp/lab-test PORT=8051 .venv/bin/python app.py
.venv/bin/python tests/test_lessons.py http://localhost:8051
```
