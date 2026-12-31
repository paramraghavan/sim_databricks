=== idea
### From notebooks to an app
You know all of the parts now. This lesson puts them together, as in a real project: a notebook that builds a report for one month, a second one that checks it, and a job that runs both.

```
job "Monthly report"      parameter: month = 2026-04

  task build                       task check
  notebook app_build      ->       notebook app_check
  writes the report                stops if the report is empty
         |                              ^
         +---- row_count (a task value) +
```

### Three kinds of values

| Kind | Goes from | Goes to | Example |
|---|---|---|---|
| **Job parameter** | The person or the schedule | All tasks | `month` |
| **Task value** | One task | A later task | `row_count` |
| **Table** | One task | Everybody | The report |

Task values are for small things: a number, a date, or a name. Data always goes through a table.

### Why two tasks and not one?
If the check fails, you see at once **which** part has the problem. You can repair the check alone, without building the report again. And other tasks, such as an email to the managers, can wait for the check.

### Why a month as a parameter?
Because the day will come when somebody says: "February was wrong. Please run it again." If the month is in the code, you change the code, and forget to change it back. With a parameter, you start the same job with `month=2026-02`.

This is called a **backfill**. It works only if a second run doesn't add the month twice. That is the work of `replaceWhere`.
=== steps
## Build the report by hand
Do: Click **Open the notebook**. It is `app_build`. Run both code cells.
Happens: A field `month` with `2026-03`, and a report with one row: 1 paid order, 100.00.
Where: The report is in **Catalog**, `workspace`, `app_lab`, `monthly_revenue`.
Why: First by hand, and then as a job. The order from March 15 is cancelled, so it doesn't count.
## Run the check by hand
Do: Click **Workspace**, open `app_check`, and run its cell.
Happens: `Rows in the report: 1`.
Why: Without a job, there is no first task that could send a value. So the notebook uses `debugValue`. That is what it is for.
## Make the job
Do: Click **Jobs**, and then **New job**. Name it `Monthly report`. Add a task with the name `build` and the notebook `app_build`. Add a second task with the name `check` and the notebook `app_check`. In the second box, under **Runs after**, make a tick at `build`.
Happens: Two boxes. `check` waits for `build`.
Where: The page **Jobs**.
Why: The name `build` must be right. The second notebook asks for the value of the task with this name.
## Run it for April
Do: In **Parameters**, write `month=2026-04`. Click **Run now**.
Happens: Both tasks succeed. The report has a second row: 2026-04, 1 paid order, 70.00.
Why: The job has filled the field `month`. You didn't change any code.
## Run it for a month without orders
Do: Change the parameter to `month=2030-01`, and run it again.
Happens: `build` succeeds, and `check` fails with `The report is empty: was the month right?`
Why: Somebody could have made a typing mistake in the month. Without the check, the job would be green, and the report empty.
=== code
## paid_revenue(orders, month)
The rule is a function: a table and a month go in, a table comes out. So you can test it, as in the lesson before.
## .option("replaceWhere", f"month = '{month}'")
Replaces only the rows of this month. Run April ten times, and April is in the report once.
## taskValues.set and taskValues.get
`set(key="row_count", value=rows)` saves a value for the later tasks. `get(taskKey="build", key="row_count", debugValue=1)` reads it. `debugValue` is used only if you run the notebook by hand.
## assert rows > 0, "..."
If the condition is false, the notebook stops with the message, and the task fails. Write a message that says what to do, not only what is wrong.
=== try
## Run April again
Run the job again with `month=2026-04`. Then look at the report:
```sql
SELECT * FROM workspace.app_lab.monthly_revenue ORDER BY month;
```
April is there once. The app is idempotent.
## What would you add?
Think of three things that a real project needs, and where they belong: a schedule on the first day of each month, a retry, and a message when it fails. You have used all three in lesson 11. Add them to this job.
=== questions
## What is the difference between a parameter and a task value?
A parameter comes from outside, and all tasks can read it. A task value is sent by one task to a later one.
## Why doesn't a second run count the month twice?
`replaceWhere` replaces the rows of that month in one transaction.
## What is a backfill?
Running a job again for a time in the past.
