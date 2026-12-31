=== idea
Come back to this page when you meet a button, and don't know what it does. The hands-on part below tries the ones that surprise people most.

### The menu on the left
Each page has one purpose. Together they follow the way of the data: it comes in, it is kept, and people use it.

![The pages of the menu. Ingest data and Pipelines bring data in. The Catalog keeps it. The SQL editor and Dashboards use it. Workspace holds the code, Jobs starts it at a set time, Compute does the work, and Query history shows what has run.](/static/img/menu.svg)

| Page | Go there to | What you find |
|---|---|---|
| **Learn** | Follow a lesson | The path of 14 lessons, and more lessons below it. This page is only in the simulator |
| **Workspace** | Write code in a notebook | Your notebooks. No data |
| **Catalog** | Find a table or a file, and see who may read it | All data. The catalog `workspace` is yours, and `samples` is [practice data](#/learn/places) |
| **Compute** | See the engine that does the work | One local Spark. In Databricks: clusters and SQL warehouses, which you start, stop, and pay for |
| **SQL** | | *Ask questions, and show the answers* |
| **SQL editor** | Ask a question in SQL | Your queries and their results |
| **Dashboards** | Show the answer to people who don't write SQL | Charts that read your tables |
| **Query history** | See what has run, and why something was slow or failed | The last 300 queries |
| **Data engineering** | | *Bring data in, and let it run by itself* |
| **Ingest data** | Upload a file | A place to drop files into a volume |
| **Pipelines** | Say which tables you want, and let the tool find the order | Tables that load only what is new |
| **Jobs** | Start notebooks, queries, or pipelines at a set time | Schedules and their runs |

Not sure where to begin? For your own file: **Ingest data**, then **SQL editor**, then **Dashboards**. When you do it every day: **Jobs**.

### At the top, on every page

| You see | What it is |
|---|---|
| **How it works** | Block diagrams of the simulator |
| **Tutorial** | The step-by-step tutorial with pictures and videos, in a new tab |
| The search box | Finds lessons by meaning. Write a question, such as `undo a mistake` |
| **Notes** | Opens and closes the panel on the right: notes about the page, and the steps of your lesson. It isn't on the page Learn |
| **Spark is running** | The engine is ready. If it is red, look in the terminal |
| **Run as** | Whose rights count. See [Run as: who is asking?](#/learn/run-as) |

### Learn

| You see | What it does |
|---|---|
| **Open the notebook**, **Open the query** | Makes the code of the lesson. If it is there already, it opens yours, with your changes |
| **Put it there for me** | Copies a practice file into its volume. **Download** gives it to you, so that you can upload it yourself |
| **Check my work** | Looks at your tables, and compares them with what the lesson expects |
| **Mark as done** | For lessons that make no table. It only sets the tick in the list |

### Workspace: your notebooks

| You see | What it does | In Databricks |
|---|---|---|
| **New Python notebook**, **New SQL notebook** | The language is only the default. A cell can start with `%sql` or `%python` | The same |
| **Import** | Opens a notebook file: `.ipynb`, `.py`, or `.sql` | The same |

### Inside a notebook

| You see | What it does | In Databricks |
|---|---|---|
| **Not attached** | No session yet. The first run starts one | You choose the compute at the top right |
| **Run all** | Runs every cell in a **new** session. So it proves that the notebook works from the top | Runs every cell, but **keeps** the old session |
| **Stop** | Ends the cell that is running. You see it only during a run | **Interrupt** |
| The field with `Python` or `SQL` | The default language of the cells | The same |
| **Clear and restart** | Forgets all variables and results. The code and the tables stay | The menu **Run** has commands to clear, and the compute menu can start a new session |
| **Export .ipynb** | Saves the notebook as a file. Jupyter, VS Code, and Databricks can open it | **File**, **Export** |
| **Schedule** | Makes a job with this notebook as its first task | The same |
| **Run**, or Shift+Enter | Runs one cell | The same |
| **+ Code**, **+ Text** | Adds a cell below. A text cell starts with `%md`. Double-click it to change it | The same |
| **↑**, **↓**, **Delete** | Moves or removes the cell. Delete asks you to click twice | In the menu of the cell |
| A tick and `0.4 s` | The cell worked, and took this time | The same |
| Fields above the cells | **Widgets**: values from outside. See [Widgets, secrets, and files](#/learn/helpers) | The same |

There is no Save button. A notebook saves itself after each change.

### A result

| You see | What it does |
|---|---|
| The small word next to a column name | The type, such as `int` or `string`. Numbers are on the right side of their column |
| A click on a column name | Sorts what you see. Click again for the other direction. The table itself doesn't change |
| **Chart** | Draws the result as bars or as a line |
| "only the first ones are shown" | There are more than 1,000 rows. The query read all of them, and the page shows the first 1,000 |

### SQL editor

| You see | What it does | In Databricks |
|---|---|---|
| **Default place** | Where a table is looked for if you write only its short name. `USE` changes it | Two fields: catalog and schema |
| The tree on the left | Click a table, and its full name goes into the query | The same |
| **Run** | Runs everything, one statement after the other. If you select a part of the text, it runs only that part | The same |
| **Save**, **Saved queries**, **New** | A query without a name is only a draft. Save it to find it again | The same |
| A field under the code | Appears when you write a parameter, such as `:city`. The value goes in safely | The same |

### Catalog

| You see | What it tells you |
|---|---|
| **Columns** | Names and types. "masked" means that some people see only `***` |
| **Sample data** | Some rows, as the person in Run as may see them |
| **History** | Every change, with its version number |
| **Lineage** | Which tables feed this one, and which tables and jobs read it. Look here before you change a table |
| **Permissions** | Which group may do what |
| **Details** | Size, number of files, and the command that made the table |
| **Query it** | Opens the SQL editor with a `SELECT` for this table |
| **In your code**, **On this computer** | At a volume, and under **Where is this table**. The first is what you write in code. The second is the real folder. Databricks shows only the first |
| **Made by** | The lesson button, query, or notebook that made it, and when |
| **Show folder** | Opens the folder in the Finder, or in the file manager of your computer. Only in this simulator |

### Compute

| You see | What it is |
|---|---|
| **Runs on** `local[4]` | This computer, with four pieces of work at the same time |
| **Spark UI** | Spark's own pages about jobs, stages, and plans |
| **Attached notebooks** | Notebooks that have a session now, and use memory |
| **Practice secrets** | Passwords for lessons. In Databricks you make them with the command line, and nobody can read them on a page |

### Dashboards

| You see | What it does |
|---|---|
| **SQL dataset** | The query behind the chart. It must be one `SELECT` |
| **Visualization** | Bar, line, a table, or a **counter**: one large number |
| **X axis**, **Y axis** | What goes along the bottom, and what the height shows |
| **Full width** | The chart takes the whole row |
| **Publish** | Makes the page for readers. **Draft** means that you are still working on it. **Unpublish** takes it back |
| **View as a reader** | The page without the edit buttons. The data still follows Run as |
| **Refresh** | Runs the queries again. A chart doesn't change by itself |

### Query history

| Column | What it tells you |
|---|---|
| **User** | Who asked |
| **From** | Who ran it: the SQL editor, a notebook, a job, a dashboard, or a button of a lesson. Click it to go there |
| **8 times** | The same statement ran 8 times in a row. A dashboard does this |
| **Seconds**, **Rows** | How long it took, and how many rows came back. Click a line to see the whole query, what it does, and why it ran |

### Ingest data

| You see | What it does |
|---|---|
| **Volume** | Where the files go |
| **Create table** | After an upload: makes a table from the file, and shows you the SQL for it |
| **Replace the table if it exists** | Without the tick, an existing table is safe, and you get an error |
| **Make a new volume** | Makes the schema, too, if it is missing |

### Pipelines

| You see | What it does |
|---|---|
| **Default catalog and schema** | Where the tables go if the code has only short names |
| **Run pipeline** | Reads only what is new |
| **Full refresh** | Empties the tables, and reads all files again. Use it after you changed the rules. If old files are gone, their rows are gone, too |
| **+ SQL file**, **+ Python file** | A pipeline can have several files. Their order doesn't matter |
| `2 new, 7 in total` | In the picture: rows of this run, and rows in the table |
| `usable_row: 1 dropped` | In the picture: a rule, and how many rows broke it |

### Jobs

| You see | What it does |
|---|---|
| **Type**, **What to run** | A task is a notebook, a query, or a pipeline that you have made before |
| **Runs after** | This task waits until the others have succeeded. You see it when there are two tasks |
| **Retries** | How often it tries again after an error. Good for a network problem, useless for a wrong path |
| **Start** | By hand, every day, every hour, every few minutes, or when a file arrives |
| **Paused** | Keeps the schedule, but doesn't start |
| **Parameters** | Values for the tasks, one `name=value` on each line |
| **Notify on failure** | The address for an email. Here nothing is sent: the run page shows you the email |
| **Repair run** | On the page of a failed run. Runs only the tasks that failed, and those that waited for them |
| "Skipped: an earlier task failed" | This task never started. Look at the one before it |
| `attempt 2` | The task failed once, and was tried again |

A schedule works only while the simulator is running. In Databricks it works at night, too.
=== steps
## See that a notebook remembers
Do: Click **Open the notebook**. Run the first code cell with Shift+Enter. Then run the second cell three times.
Happens: The second cell prints 1, then 2, then 3. The field **Not attached** at the top changes to **Attached to Spark**.
Why: The variable `visits` lives in the session. The session stays between two runs of a cell.
## Forget everything
Do: Click **Clear and restart**. Then run only the second cell.
Happens: A red error: `name 'visits' is not defined`.
Why: The session is new, and the first cell hasn't run in it. This is the most common reason why a notebook works for you, and fails for a colleague, or at night in a job.
## Prove that it works from the top
Do: Click **Run all**.
Happens: All cells run again, and the second one prints 1.
Why: Here, Run all always takes a new session. In Databricks, it keeps the old one. There, start a new session first if you want the same proof.
## Stop something
Do: In the last cell, change `range(3)` to `range(60)`. Run the cell, and click **Stop** at the top.
Happens: The cell ends early, with a message that it was stopped.
Why: Everybody starts a query once that is much too large. You don't have to wait for it.
## Sort a result, and let it draw
Do: Look at the result with the cities. Click the name of the column `sales`, and click it again. Then click **Chart**.
Happens: The rows change their order, first up and then down. Then you see bars.
Why: This is only for your eyes. To keep an order, write `ORDER BY` in the query.
## Use a parameter
Do: Click **SQL editor**, then **New**. Paste the code below. A field `city` appears under it. Write `Austin`, and click **Run**.
```
SELECT * FROM VALUES ('Austin', 120), ('Boston', 80) AS t(city, sales) WHERE city = :city
```
Happens: One row, for Austin.
Why: A value in a field can't break the query, or change it. Text that you glue together can.
## Run only a part
Do: Paste these two lines into the editor. Select only the second line with the mouse, and click **Run**.
```
SELECT 'first' AS line;
SELECT 'second' AS line;
```
Happens: Only one result, `second`.
Why: This is useful in a long script. But be careful with `DELETE`: if you forget to select the line with `WHERE`, everything is deleted.
## Take a notebook with you
Do: Go back to the notebook, and click **Export .ipynb**. Then click **Workspace**, **Import**, and choose the file that was just saved.
Happens: A second notebook with the same cells opens.
Where: The file is in the download folder of your browser. The new notebook is on the page **Workspace**.
Why: In this way you take your work from here to a real Databricks workspace, and back.
=== code
## visits = visits + 1
Python reads the old value first. If there isn't one in this session, it is an error.
## time.sleep(1)
Waits one second. Here it only makes the cell slow enough to stop.
=== try
## Make a job from a notebook
In the notebook, click **Schedule**. The job page opens, with the task filled in. Set **Start** to every day, tick **Paused**, and click **Save**. On the page **Jobs**, the column Starts says "Paused".
## Look at the lineage of a table
Do lesson 6 first. Then open `orders_silver` in the **Catalog**, and click **Lineage**. It names the Bronze table as its source.
=== questions
## What is the difference between Run all and running the cells one by one?
One by one, the cells use what is already in the session, also from code that you deleted long ago. Run all in this simulator starts with nothing. In Databricks, Run all keeps the session, so start a new one first.
## Run pipeline or Full refresh?
Run pipeline reads only new rows. Full refresh empties the tables, and reads everything again. Take it only if the rules have changed, and all source files are still there.
## A task in a job says Skipped. Is it broken?
No. A task before it failed, so this one never started. Repair the first one, and click Repair run.
