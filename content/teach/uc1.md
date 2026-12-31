=== known
| You know | In Databricks |
|---|---|
| `spark.read.csv("s3://...")` | The same, with a path that begins with `/Volumes/`. Or `read_files` in SQL |
| Copy the file to the server | Upload it on the page **Ingest data** |
=== idea
### A file needs a place that Databricks can reach
![A file on your laptop is uploaded into a volume. A query reads it there, and saves it as a table](/static/img/l-uc1.svg)

A volume for files that have just arrived is often called `landing`. Don't change files in it. If a value is wrong, correct it in a later table, so that you can always see what was sent.
=== steps
## Make the schema and the volume
Do: Click **Open the query**. The first one, `uc1_a_make_a_place`, is open. Click **Run**.
Happens: You get the schema `shop_demo`, and in it the empty volume `landing`.
Where: **Catalog**, `workspace`, `shop_demo`, `landing`. The page shows its path, and that it has no files.
Why: You make the boxes from the outside to the inside: first the schema, and then the volume in it. All later lessons of the project use them.
## Upload the file
Do: Click **Download** under Practice files. Then click **Open Ingest data**, choose `workspace.shop_demo.landing`, and drop the file on the page. Or click **Put it there for me**.
Happens: The file is copied into the volume. Its path is `/Volumes/workspace/shop_demo/landing/orders_2026-03-01.csv`.
Where: **Catalog**, `workspace`, `shop_demo`, `landing`. Click the volume, and you see the file. Click the file, and you see its text.
Why: It is still only a file. There is no table yet, and nobody has checked what is in it.
## Read it, and save it as a table
Do: Go back to the lesson, and click **Open the query**. Under the title, click the second query, `uc1_b_look_and_save`. Click **Run**.
Happens: The first result shows the 5 rows of the file. Then the table `first_look` is made. The last result shows three groups: `paid` 2, `PAID` 1, and `cancelled` 2.
Where: **Catalog**, `workspace`, `shop_demo`, `first_look`. The table is next to the volume, in the same schema.
Why: Always look before you save. A header in the wrong place, or a wrong separator, is easy to see in the first five rows.
## Find the problems
Do: Read the 5 rows slowly, and write down everything that looks wrong.
Happens: `paid` and `PAID` count as different values. Order 4 is there twice. Order 3 has the amount `abc`. The name ` Ben ` has spaces around it.
Why: This is normal for real data. Lessons 5 and 6 load the same file properly, and clean it.
=== more
## Two kinds of volumes
| Kind | Who looks after the storage | After `DROP VOLUME` |
|---|---|---|
| **Managed** | Databricks. You only give a name | The files are removed too, after some days |
| **External** | You. It points to a folder in your own cloud storage | The files stay where they are |

Not sure? Take a managed volume. It is what `CREATE VOLUME` makes when you don't give a `LOCATION`. Take an external volume when other programs already write into that folder. This lab has managed volumes only.
## Who may use it?
A volume has permissions, just like a table. `READ VOLUME` lets somebody read the files, and `WRITE VOLUME` lets them add and delete files. They also need `USE CATALOG` and `USE SCHEMA` for the boxes around it.
=== code
## CREATE VOLUME IF NOT EXISTS
```
CREATE VOLUME IF NOT EXISTS workspace.shop_demo.landing;
```
Makes a managed volume, because there is no `LOCATION`. `IF NOT EXISTS` lets you run it again without an error. The name has three parts, like the name of a table.

In a real workspace you need the right to do this: `CREATE VOLUME` on the schema, and `USE SCHEMA` and `USE CATALOG`.
## read_files
```
SELECT *
FROM read_files('/Volumes/workspace/shop_demo/landing/',
                format => 'csv', header => true);
```
`read_files` reads files as if they were a table. You give it a folder, and it reads **all** of the files in it. `header => true` says that the first line has the column names.

It also guesses the type of each column. The amount becomes text here, because one value is `abc`.

It remembers nothing. If you run it tomorrow, it reads every file again. That is fine for a first look, and wrong for a daily load. Lesson 5 has the answer.
## CREATE OR REPLACE TABLE ... AS SELECT
Saves the result of the query as a Delta table. From then on, the table and the file are independent: delete the file, and the table still has its rows.
=== try
## See your volumes and files with SQL
```sql
SHOW VOLUMES IN workspace.shop_demo;
LIST '/Volumes/workspace/shop_demo/landing/';
```
The first one lists the volumes of a schema. The second one lists the files of a volume, with their size.
## Make a volume of your own, and remove it
```sql
CREATE VOLUME IF NOT EXISTS workspace.shop_demo.playground;
SHOW VOLUMES IN workspace.shop_demo;
DROP VOLUME workspace.shop_demo.playground;
```
Use a volume like this for your own tests, so that you don't put test files into `landing`.
## Forget a box
```sql
CREATE VOLUME workspace.not_there.landing;
```
The error says that the schema wasn't found. Read it carefully: it names the box that is missing. This is the most common mistake with volumes.
=== questions
## What is the difference between a volume and a table?
A volume holds files, and you use it by a path. A table holds rows and columns, and you use it by a name. Both belong to a schema, and both have permissions.
## What must be there before you can make a volume?
Its catalog and its schema.
## You drop a managed volume. What about its files?
They are removed too, after some days. With an external volume, the files stay in your storage.
## You delete the CSV file. Is the table first_look empty now?
No. The table has its own copy of the rows.
## Why isn't read_files good for a daily load?
It reads all of the files each time. You would load the old files again and again.
