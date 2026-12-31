=== idea
### What is Run as?
At the top right you see **Run as**, and `You (owner)`. It answers one question: **who is asking?** Every query has a person behind it. The same query can give rows to one person, and an error to another.

### Why is it there?
Nearly every company has rules: analysts may read the results, but not the raw data. You can't learn this with one person who may do everything. And the owner never notices that a right is missing. So the simulator has three people, and you can play each of them.

![Three rows. The owner is in the groups admins and support, has all rights, and gets the rows. Ana, an analyst, is in the groups analysts and shop_readers, has only what analysts were given, and gets an error at first. Ben, a builder, is in the group shop_builders, and gets an error at first.](/static/img/run-as.svg)

Rights go to **groups**, and not to single people. When somebody new comes to the team, you add them to the group, and they have everything that they need.

### What changes when you switch?

| It follows Run as | It always runs as the owner |
|---|---|
| The SQL editor | Jobs, also when you click **Run now** |
| Notebooks. After a switch, the next run starts a new session, and the variables are gone | Pipelines |
| The sample rows on the page Catalog | **Check my work** in a lesson |
| Dashboards, also a published one | **Put it there for me** in a lesson |

Run as changes the rights on **data**. The menu, the notebooks, and the buttons stay the same for all three. In Databricks, notebooks, jobs, and dashboards have permissions of their own.

### How is it in real Databricks?
There is no such switch. You sign in, and you are yourself. To see what an analyst sees, you ask one, or you use a test account.

But the question "who is asking?" is everywhere, and in some places you really find the words **Run as**:

| Place | Whose rights count? |
|---|---|
| A query or a notebook | Yours |
| A **job** | The person in the field **Run as** of the job. At first, this is the person who made it |
| A **pipeline** | It has a Run as setting, too. This identity also owns the tables that the pipeline makes |
| A published **dashboard** | The author chooses: the rights of the person who published it, or the rights of each reader |

For a job in production, don't use a person. People go on holiday, change teams, and leave. Use a **service principal**: an account for a program. Then the job doesn't stop when somebody leaves.
=== steps
## Ask who you are
Do: Look at the top right. **Run as** must say `You (owner)`. Click **Open the query**, and then **Run**.
Happens: One row: you are `you`, you aren't in the group `analysts`, and you are in the group `support`.
Why: `current_user()` is the name that the rights are checked for.
## Become Ana
Do: At the top right, change **Run as** to `ana (analyst)`. Click **Run** again.
Happens: The query is the same, and the answer is different: now it is `ana (analyst)`, and she is in the group `analysts`.
Why: Nothing in the code has changed. Only the person has.
## Make a table as the owner
Do: Change **Run as** back to `You (owner)`. At the top, click the query `run_as_b_make_a_table`, and then **Run**.
Happens: You see three customers.
Where: **Catalog**, `workspace`, `run_as_lab`, `customers`.
Why: Who makes a table is its owner, and may do everything with it.
## Try to read it as Ana
Do: Change **Run as** to `ana (analyst)`. Click the query `run_as_c_read_it`, and then **Run**.
Happens: A red error: `INSUFFICIENT_PERMISSIONS`. It says which right Ana doesn't have: `USE CATALOG` on `workspace`, or `USE SCHEMA` if you have done lesson 13 already.
Why: Nobody has given her anything. In Unity Catalog, no rights means no access. The message names the first right that is missing.
## Give the right to her group
Do: Change **Run as** to `You (owner)`. Click the query `run_as_d_give_the_right`, and then **Run**.
Happens: Three lines with `OK`, and a list of what the group `analysts` may do now.
Where: **Catalog**, `customers`, the tab **Permissions**.
Why: Reading a table needs three rights: use the catalog, use the schema, and select. The owner gives them, because Ana can't give herself anything.
## Read it as Ana again
Do: Change **Run as** to `ana (analyst)`. Click the query `run_as_c_read_it`, and then **Run**.
Happens: Now Ana sees the three customers.
Why: The query didn't change, and the table didn't change. The group has the right now.
## See who has asked
Do: Click **Query history** in the menu, and look at the column **User**.
Happens: Some lines are from `you`, and some are from `ana (analyst)`. Her first try has the result Failed.
Why: In a company, this is how you find out who read a table, and who needs help with rights.
## Change back
Do: Set **Run as** to `You (owner)`.
Happens: A short message at the bottom says that you are the owner again.
Why: The simulator remembers your choice, also tomorrow. If a later lesson says `INSUFFICIENT_PERMISSIONS`, look here first.
=== code
## current_user()
The name of the person who asks.
## is_account_group_member('analysts')
`true` if this person is in the group. You can use it in a view, a row filter, or a mask, to show different things to different groups.
## GRANT USE SCHEMA, SELECT ON SCHEMA ... TO `analysts`
Two rights in one line, for the whole schema. They also count for tables that you make there tomorrow. The name of the group is in backticks.
=== try
## Can Ana change the table?
As Ana, run
```sql
UPDATE workspace.run_as_lab.customers SET city = 'Paris' WHERE id = 1;
```
It is refused: she has `SELECT`, but not `MODIFY`. Reading and changing are separate rights.
## Be Ben
Change **Run as** to `ben (builder)`, and read the table. It fails, because Ben isn't in the group `analysts`. Which line would you write for him?
```sql
GRANT USE CATALOG ON CATALOG workspace TO `shop_builders`;
GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA workspace.run_as_lab TO `shop_builders`;
```
Run it as the owner. Builders may change the table, too.
## Take a right away
As the owner:
```sql
REVOKE SELECT ON SCHEMA workspace.run_as_lab FROM `analysts`;
```
Become Ana, and read the table: it is refused again. Then run `run_as_d_give_the_right` once more, or the check fails.
=== questions
## What does Run as do in this simulator?
It chooses the person whose rights are checked: the owner, an analyst, or a builder. It is there so that you can test rights alone, on one computer.
## Does Databricks have Run as?
Not as a switch at the top. You are the person who signed in. But a job has the field Run as, and a pipeline has a Run as setting.
## Why should a production job run as a service principal?
A service principal is an account for a program. A person can leave, or lose a right, and then the job fails. The service principal stays, and it has only the rights that the job needs.
## A query works for you, but your colleague gets INSUFFICIENT_PERMISSIONS. What do you do?
Read which right is missing. Give it to the group of the colleague, and not to the person. Then test it as that person, because as the owner you never see the problem.
