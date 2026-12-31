=== known
| You know | In Databricks |
|---|---|
| One cluster that is always there | Compute that starts when you need it, and stops when you don't |
| `--num-executors`, `--executor-memory` | **Serverless**: Databricks chooses. Or a cluster, where you choose |
| Tables live on the cluster (HDFS) | Tables live in cloud storage. Stop the compute, and they are still there |
=== idea
### Your tables are in one place. The computers come and go.
![A person in a notebook, a job, and a dashboard each use their own kind of compute. All of them read the same tables in storage. Below, a day of a cluster without auto-stop: 10 hours of work, and 14 hours that you pay for nothing](/static/img/l-compute.svg)

Before code can run, you connect it to compute. Ask one question: who is working? A person, a job, or somebody who reads a report?

If your company has **serverless**, begin with it. You choose no machines, and it starts in seconds. For all other compute, set a short **auto-stop**. This simulator has one engine on your computer, so there is nothing to choose, and no bill.
=== steps
## Look at the engine of the lab
Do: Click **Compute** in the menu.
Happens: One engine, with its version and the number of cores.
Why: In real Databricks, this page lists your clusters and SQL warehouses, with a button to start and stop each one.
## Calculate what an idle cluster costs
Do: Go back to the lesson, and click **Open the query**. Click **Run**.
Happens: The first result says 56 DBUs for one night, and 1,120 for a month of 20 nights. The numbers are made up. The way to calculate is real.
Why: The cluster did nothing in this time. With an auto-stop after 30 minutes, it would be 2 DBUs for each night.
## Calculate how long a job takes
Do: Look at the second result.
Happens: 160 equal pieces of work take 10 rounds on 16 cores, and 5 rounds on 32 cores. On 320 cores it is still 1 round.
Why: More machines help only while there are pieces that wait. Half of 320 cores have nothing to do, and you pay for them.
## See which queries took the most time
Do: Look at the last result. Then click **Query history** in the menu.
Happens: The queries of this lab, the slowest first.
Where: **Query history** shows them on a page. The table behind it is `system.query.history`.
Why: In real Databricks you have the same table, and one for the cost: `system.billing.usage`. Begin there before you buy a larger size.
=== more
## The three parts of the platform
Think of a restaurant. The front desk takes the orders, the kitchen cooks, and the pantry holds the food. If you close the kitchen at night, the pantry isn't empty.

| Part | What it does | Where it runs |
|---|---|---|
| **Control plane** | The website, notebooks, schedules, and APIs | In the account of Databricks |
| **Compute plane** | Runs your code | Classic: in your cloud account. Serverless: in the account of Databricks |
| **Storage** | Holds the files of the tables | Usually in your cloud account |
## What happens when you press Run
1. Your query goes to the control plane.
2. Unity Catalog checks whether you may read the table.
3. Compute reads only the files that it needs.
4. If there is a lot to do, Spark splits it over several machines.
5. The result comes back to your browser.
## Serverless or classic?
Serverless isn't one more type. It is a way to run each of the types, without choosing machines. It is like a taxi: there when you need it. Classic is a rental car: you choose the model, and you also pay while it stands still.

| Question | Serverless | Classic |
|---|---|---|
| Who chooses and starts the machines? | Databricks | You |
| How fast does it start? | Usually seconds | Usually minutes |
| What do you pay? | One bill | Databricks, and your cloud provider for the machines |
| When do you need it? | For most new work | For RDDs, R, special machines, or setup scripts |
## What drives the bill
Databricks counts in **DBUs** (Databricks Units). A larger cluster, or one that runs longer, uses more of them. The most common waste is a computer that runs and does nothing.

- Set a short auto-stop.
- Run scheduled jobs on job compute. It normally costs less than an all-purpose cluster.
- Put tags on compute, such as the team, so that you can see who spent what.
- A larger warehouse isn't always dearer. If it is finished in half the time at twice the price, the cost is the same.
## Larger, or more?
Think of the checkout lanes in a supermarket. One very full cart needs a faster lane: a **larger size**. A long line of people needs more lanes: **more clusters**.
=== code
## ceil(160 / cores)
Rounds up. 160 pieces on 320 cores are half a round, and there is no half round.
## system.query.history
A table that the system fills by itself. You only read it.
=== try
## Change the auto-stop
```sql
SELECT minutes AS auto_stop_minutes, 4 * minutes / 60 AS dbu_each_night
FROM VALUES (10), (30), (120), (840) AS t(minutes);
```
840 minutes is the whole night, from 18:00 to 8:00.
## One large piece
```sql
SELECT cores, greatest(ceil(160 / cores), 40) AS minutes
FROM VALUES (16), (32), (320) AS t(cores);
```
Each piece takes one minute, but one piece takes 40. The job now needs 40 minutes, with any number of cores. This is skew, and money doesn't solve it. The lesson [Fix a slow join](#/learn/ps-skew) does.
=== questions
## What is the control plane?
The part that Databricks runs to organize the work: the website, the APIs, and the schedules. The compute plane runs the code.
## Does stopping a cluster delete your tables?
No. Tables are files in cloud storage. But a file on the disk of the cluster itself is lost.
## All-purpose or job compute for a nightly job?
Job compute. It exists only for the run, costs less, and nobody's notebook can slow it down.
## At 9 o'clock, 50 people open a dashboard, and the queries wait. A larger size, or more clusters?
More clusters. A larger size helps one heavy query.
## The first query in the morning takes a minute, and the next one two seconds. Why?
The warehouse was stopped, and had to start.
