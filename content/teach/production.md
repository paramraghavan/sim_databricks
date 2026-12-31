=== known
| You know | In Databricks |
|---|---|
| Git, branches, and reviews | The same. A **Git folder** connects a folder on the page Workspace with your repository |
| A deployment script | A **bundle**: your jobs and pipelines as a file, for development and for production |
| A technical user | A **service principal**: an account for a program, which runs the job |
=== idea
### "It works in my notebook" isn't enough
![You write in a development catalog, a colleague reviews the change in Git, a bundle deploys it, a service principal runs it in production, and an alert tells you when something is wrong](/static/img/l-production.svg)

At night, nobody sits next to your code. So nobody clicks a production job together by hand: a **bundle** is a file that describes the job, and `databricks bundle deploy -t prod` puts it into production.

You practise the four habits here. The simulator has no Git folders and no bundles, so you try those at work.
=== steps
## Load one day, twice
Do: Click **Open the notebook**, and run the first three code cells.
Happens: `load_blind` has 4 rows after two runs. `load_day` has 2.
Where: **Catalog**, `workspace`, `prod_lab`: `sales_blind` and `sales`.
Why: This is habit 1. The function `load_day` first removes the day, and then writes it, in one commit.
## Repeat an old day
Do: Run the next cell. It loads March 1 again, with a corrected price.
Happens: March 1 has the new amount. March 2 didn't change.
Why: This is habit 2. The day is a parameter, so you need no new code for the repair.
## Stop when the numbers are wrong
Do: Run the next cell.
Happens: `The checks are fine`, and then the error `Gold and Silver disagree`. **This is right.** The notebook spoils Gold on purpose.
Why: This is habit 3. In a job, this is a task of its own before the dashboard. If it fails, people still see the numbers of yesterday, and they are right.
## Notice that nothing came
Do: Run the last cell.
Happens: `The newest day is 2026-03-02`, how many days old it is, and `LATE`.
Why: This is habit 4. No error happened, and still something is wrong.
=== more
## What a bundle looks like
In Databricks, a **Git folder** connects a folder with a repository. You work in a branch, somebody reads your change, and only then it goes to production.

A job that you made with clicks is hard to read and to repeat. So write it into a file. Databricks calls this a **bundle** (Declarative Automation Bundles, before: Databricks Asset Bundles):

```
resources:
  jobs:
    daily_orders:
      name: daily_orders
      schedule:
        quartz_cron_expression: "0 0 6 * * ?"     # every day at 6:00
        timezone_id: UTC
      email_notifications:
        on_failure: ["data-team@example.com"]
      tasks:
        - task_key: load_orders
          pipeline_task:
            pipeline_id: ${resources.pipelines.orders.id}
        - task_key: check_gold
          depends_on:
            - task_key: load_orders
          max_retries: 1
          sql_task:
            warehouse_id: ${var.warehouse_id}
            file:
              path: ./checks/gold_matches_silver.sql
```

Then `databricks bundle validate`, `databricks bundle deploy -t dev`, and after the review `-t prod`. This lab has no Git folders and no bundles, so read this part, and try it at work.
## A retry isn't always harmless
A task adds 100 orders, commits, and then loses its connection. The job thinks that it failed, and runs it again. With `INSERT`, there are 200 rows. With `MERGE`, 100.
## Before you say "it is ready"
| Area | Done when |
|---|---|
| Code | The rules are in functions with tests. No paths and passwords in the code |
| Types | CSV and JSON have a schema. Bad rows are put aside, and not dropped |
| Repeat | Every load can run twice |
| Quality | Checks for empty input, missing keys, and duplicates |
| Operation | Retries, a time limit, and an alert. One checkpoint for each stream |
| Rights | Groups have the rights, and only those that they need |
=== code
## .option("replaceWhere", f"day = '{day}'")
Replaces only the rows of this day, in one commit. If the new data has rows of another day, Delta stops.
## raise ValueError(...)
An error on purpose. The task becomes red, and the next tasks don't run. `assert_true` does the same in SQL.
## datediff(current_date(), max(day))
How many days ago the newest row is. Put a limit on it that fits your data. A shop that is closed on Sundays needs a limit of 2.
=== try
## Make a job from it
Click **Jobs**, and then **Create job**. Add a task with this notebook, and an email address for failures. Click **Run now**. The run fails at the check, and **Repair run** is there for you. In the message, you see what the team would get.
## Development and production with one name
Add a cell at the end of the notebook:
```python
target = "dev"                                    # a job gives this as a parameter
catalog = {"dev": "workspace", "prod": "shop"}[target]
print(f"This run writes to {catalog}.prod_lab.sales")
```
The code is the same in both places. Only the parameter differs.
=== questions
## What makes a task safe to retry?
Running it twice gives the same result as running it once.

## All tasks are green, but the dashboard is old. What happened?
Probably no new data arrived. Check the newest date in each layer.

## Task 4 of 6 failed. Must you run everything again?
No. Repair run starts the failed task, and those that depend on it.

## Why should a service principal run the job, and not you?
The job goes on when you leave the team, and it has only the rights that it needs.

## What does a bundle give you?
The job is a file in Git. Others can review it, and the same file makes the job in development and in production.
## You have finished the path. What now?
Build something small with your own file: the lesson [A notebook to copy for your own files](#/learn/starter) is made for it. Then open **More lessons** on the page Learn only when you need one, such as [Read an error message](#/learn/debug), [Keep history with SCD1 or SCD2](#/learn/uc8), or [Fix a slow join](#/learn/ps-skew). Before an interview, do the [Refresher](#/learn/refresher).
