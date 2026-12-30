=== idea
### From clicking to a job
Until now you started every step yourself. A **job** does it for you: at a fixed time, in the right order, and it tells you when something goes wrong. In Databricks this is called Lakeflow Jobs.

### The words

| Word | Meaning |
|---|---|
| **Job** | The whole thing, with a name, a schedule, and people to tell |
| **Task** | One step of it, such as one notebook |
| **Dependency** | "Start this task only after that one" |
| **Run** | One execution of the job. Every run is kept, with its results |
| **Trigger** | What starts it: a time, a new file, or you |
| **Repair run** | Do only the failed tasks again, and those that come after them |

Tasks with dependencies form a graph without circles. People call it a **DAG**.

### A good daily load has four parts

```
load new files  ->  clean them  ->  build Gold  ->  CHECK the result
```

The last part is easy to forget. A job can end without an error, and the numbers can still be wrong. For example: the supplier sent an empty file. So the last cell asks questions, and stops the job if the answer is wrong. It is better to have no report than a wrong one that everybody trusts.

### Plan for failure
Jobs fail: a file is late, a folder was renamed, the network has a problem. Three habits help:

- **Every step can run twice.** `COPY INTO` skips old files, `MERGE` doesn't add an order again, and Gold is rebuilt. So the answer to most failures is: run it again.
- **Retries** help against problems that go away, such as a network error. They don't help against a wrong path.
- **Notify somebody.** Nobody looks at a job that fails quietly.

### When should the job start?

| Start | Use it when |
|---|---|
| On a schedule | People expect the result at a fixed time. The usual choice |
| When a file arrives | Nobody can say when the file comes |
| When a table changes | Another team fills the table first |
| Continuously | The data must be fresh all day |
| By hand | You test, or repair something |
=== steps
## Run the notebook by hand
Do: Click **Open the notebook**, and then **Run all**.
Happens: Every cell gets a green tick, and nothing changes. The numbers are the same as in lessons 2 to 4.
Where: The notebook `daily_load` is on the page **Workspace**. A notebook is code, so it isn't in the catalog.
Why: First make sure that the code works. Then automate it. A second run without new files is also the test that the load is idempotent.
## Make the job
Do: Click **Open Jobs**, and make a new job. Give it a name. Click **+ Add task**, and choose the type `Notebook` and the notebook `daily_load`.
Happens: You see one box, for one task. A job with more tasks shows the boxes with arrows between them.
Where: The page **Jobs**, in the menu under Data engineering.
Why: The job doesn't copy the code. It runs the notebook as it is at that time. So if you change the notebook, the next run uses the change.
## A new file arrives, and the job runs
Do: Come back to this page, and click **Put it there for me**. Then open the job again, and click **Run now**. When it is finished, open the run.
Happens: Bronze has 7 rows. Silver has 4 orders, and order 1 now costs 120. Gold has 180 minus 100 plus 120 = 200 dollars for March 1, and 60 for March 2.
Where: The file is in **Catalog**, `workspace`, `shop_demo`, `landing`. The run is on the page of the job.
Why: The second file has a correction and a new order. `MERGE` updated one, and inserted the other. You see the result of each cell, exactly as it was in that run.
## Add a schedule and a message
Do: In the job, add a schedule for every day at 06:00. Write an address under **Notify on failure**.
Happens: The job shows its next start. The lab must be running at that time. It sends no email. The page of a failed run shows the message instead.
Why: Think about the time zone. "6:00" in the wrong time zone may be before the file arrives.
## Make it fail
Do: In the notebook, change the folder in `COPY INTO` to one that doesn't exist, such as `/Volumes/workspace/shop_demo/wrong/`. Run the job, and open the failed run.
Happens: The first cell is red, with the error. The cells after it didn't run.
Why: The cells after a failure must not run. They would build a report from old data. Practise reading an error now, and not when the manager is waiting.
## Repair it
Do: Change the folder back. In the failed run, click **Repair run**.
Happens: The failed task runs again, and the run turns green.
Why: In a job with ten tasks, the seven that worked aren't repeated. That saves time and money.
=== code
## The notebook has nothing new
The first three cells are the queries of lessons 2, 3, and 4, one after another. That is the idea: you build and test each step alone, and then put them together.
## assert_true(count(*) > 0, 'Silver has no orders')
`assert_true` does nothing when the condition is true. When it is false, it stops with your message, and the task fails. Write a message that helps the person who reads it at 6 in the morning.
## The second assert_true
It compares the sum of the paid orders in Silver with the sum in Gold. This is the reconciliation from lesson 4. If somebody changes a filter in only one place, this check finds it.
=== try
## What did the second file change?
```sql
SELECT source_file, count(*) AS rows FROM workspace.shop_demo.orders_bronze GROUP BY source_file;
SELECT * FROM workspace.shop_demo.daily_sales ORDER BY order_date;
```
Two files, with 5 and 2 rows, and two days in Gold.
## Two tasks, one after the other
Make a second notebook with one cell: `SELECT * FROM workspace.shop_demo.daily_sales`. Add it to the job as a second task that depends on the first one. Run the job, and look at the order. Then break the first task again: the second one doesn't start.
=== questions
## A job has ten tasks, and number 8 failed. What do you do?
Find the cause in the error of the failed task, correct it, and click **Repair run**. Only the failed task and those after it run again.
## Will a retry help if the path is wrong?
No. It fails the same way each time. Retries help against problems that go away by themselves.
## Why does a job need checks if every cell worked?
Because "no error" doesn't mean "right". An empty file loads without an error, and the report is still wrong.
## Schedule, or file trigger?
A schedule, if people expect the result at a fixed time. A file trigger, if nobody can say when the file comes.
