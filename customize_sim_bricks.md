# Customize sim_bricks

How to change the practice data, the lessons, the notes, and the look, so that sim_bricks fits your students. Most changes need no programming: you edit a text file.

| I want to | Go to | Needs a restart |
|---|---|---|
| Use my own data in a class | [1. Your own data, without code](#1-your-own-data-without-code) | No |
| Change the tables in `samples` | [2. The samples](#2-the-samples) | Yes |
| Change the files that a lesson loads | [3. Practice files](#3-practice-files) | Yes |
| Change the text of a lesson, or a note | [4. Texts and notes](#4-texts-and-notes) | No |
| Add my own lesson | [5. A new lesson](#5-a-new-lesson) | Yes |
| Make the path shorter, or change its order | [6. The path](#6-the-path) | Yes |
| Change a picture | [7. Pictures](#7-pictures) | No |
| Add people and groups to **Run as** | [8. People and groups](#8-people-and-groups) | Yes |
| Change the name and the colors | [9. Name and colors](#9-name-and-colors) | Name: yes |
| Give it to my students | [11. Share it](#11-share-it) | |

To restart, press Ctrl+C in the terminal, and start `./run.sh` again. When no restart is needed, reload the page in the browser.

## Before you change something

1. **Commit first.** Then `git diff` shows what you changed, and `git restore <file>` brings a file back.
2. **Try it with empty data.** This starts a second simulator, and doesn't touch your own tables:

```bash
LAB_DATA_DIR=/tmp/lab-try PORT=8051 LAB_SPARK_UI_PORT=4051 ./run.sh
```

   Open http://localhost:8051. When you are done, press Ctrl+C, and delete the folder `/tmp/lab-try`.
3. **Know where things are:**

   | Folder or file | What it is |
   |---|---|
   | `content/lessons.json` | Title, code, practice files, and checks of each lesson |
   | `content/teach/<id>.md` | The text of each lesson |
   | `content/notes.md` | The notes on the right side |
   | `static/img/` | The pictures |
   | `lab/engine.py` | The samples, and the people in **Run as** |
   | `data/` | Everything that you and your students make. It isn't in Git |

## 1. Your own data, without code

This is the best way for one class, for example with a small file from your company. Use invented or anonymous rows, and no real names of customers.

1. Open the **SQL editor**, and run:

```sql
CREATE CATALOG IF NOT EXISTS training;
CREATE SCHEMA IF NOT EXISTS training.sales;
CREATE VOLUME IF NOT EXISTS training.sales.files;
```

2. Open **Ingest data**. Choose the volume `training.sales.files`, and upload your CSV, JSON, or Parquet file.
3. On the same page, make a table from the file. Or do it with SQL:

```sql
CREATE OR REPLACE TABLE training.sales.returns AS
SELECT * FROM read_files('/Volumes/training/sales/files/returns.csv',
                         format => 'csv', header => true);
```

4. Look at it in **Catalog**, `training`, `sales`.
5. Do your students use **Run as**? Then give the analysts the right to read it:

```sql
GRANT USE CATALOG ON CATALOG training TO `analysts`;
GRANT USE SCHEMA ON SCHEMA training.sales TO `analysts`;
GRANT SELECT ON TABLE training.sales.returns TO `analysts`;
```

These tables are in the folder `data`. If you delete that folder, they are gone. If the data must be there for everybody after the first start, add it to the samples.

## 2. The samples

The catalog `samples` has three tables with invented rows. The function `_make_samples` in `lab/engine.py` makes each one at the start, **only if it isn't there yet**.

| Table | Rows | Used in |
|---|---|---|
| `samples.nyctaxi.trips` | 6,000 | Lessons 1 and 2, `helpers`, `ps-lazy` |
| `samples.tpch.customer` | 300 | Lesson 2 shows it |
| `samples.tpch.orders` | 3,000 | Lesson 2 shows it |

### Change a sample table

Example: 20,000 taxi trips in place of 6,000.

1. Stop the simulator.
2. In `lab/engine.py`, find `_make_samples`, and then `CREATE TABLE samples__nyctaxi.trips`. Inside the code, a catalog and a schema are joined with two underscores: `samples__nyctaxi` is `samples.nyctaxi`.
3. Change the number in `range(0, 6000, 1, 1)` to `20000`.
4. The old table is still there, so the new code would be skipped. For **one** start, change two more things:

   | Before | For one start |
   |---|---|
   | `if "trips" not in have:` | `if True:` |
   | `CREATE TABLE samples__nyctaxi.trips AS` | `CREATE OR REPLACE TABLE samples__nyctaxi.trips AS` |

5. Start the simulator, and check: `SELECT count(*) FROM samples.nyctaxi.trips`.
6. Change these two things back, and keep the new number.

A new student has no `data` folder, and gets the new table at the first start.

- **Keep the names of the columns.** The lessons use them. You can add columns.
- The random numbers have a fixed start, such as `rand(3)`. So everybody gets the same rows, and you can talk about the same results in class.
- The numbers that you see in the tutorial pictures and videos will be different from yours.

### Add a sample table from a CSV file

1. Make the folder `content/samples`, and put your file into it, for example `stores.csv`:

```csv
store_id,city,opened
1,Austin,2024-03-01
2,Denver,2025-06-15
3,Portland,2026-01-10
```

2. In `lab/engine.py`, find `def _make_samples(s):`. Add this at the end of the function, with four spaces in front of the first line:

```python
    raw_sql(s, "CREATE SCHEMA IF NOT EXISTS samples__shop")
    if not raw_sql(s, "SHOW TABLES IN samples__shop LIKE 'stores'").collect():
        from . import patches
        with patches.off():
            (s.read.csv(str(store.ROOT / "content/samples/stores.csv"), header=True, inferSchema=True)
              .write.saveAsTable("samples__shop.stores"))
```

3. Start the simulator. The table is in **Catalog**, `samples`, `shop`, `stores`. Everybody can read it, and nobody can change it.

For a JSON or Parquet file, use `s.read.json(...)` or `s.read.parquet(...)`.

## 3. Practice files

These are the small files behind the button **Put it there for me**. They are inside `content/lessons.json`, in the part `files` of a lesson:

```json
"files": [
 {
  "name": "orders_2026-03-01.csv",
  "text": "order_id,customer,order_date,amount,status,updated_at\n1,Ana,2026-03-01,100.00,paid,2026-03-01 09:00:00\n",
  "to": "workspace.shop_demo.landing"
 }
]
```

`text` is the file itself. `\n` is the end of a line. `to` is the volume.

If you change a file, change these three things, too:

1. **The same file in other lessons.** `orders_2026-03-01.csv` is in the lessons `uc1`, `uc6`, and `starter`. `orders_2026-03-02.csv` is in `uc5`, `uc6`, and `starter`.
2. **The checks.** `want` has the rows that the check expects. If you add an order, "first_look has 5 rows" is wrong.
3. **The text** in `content/teach/<id>.md`, where it says how many rows appear.

The orders go through the whole path, from lesson 4 to lesson 14. So the easy way to get another story is a new lesson, and not another file in the path.

## 4. Texts and notes

**A lesson:** open `content/teach/<id>.md`. To find the id, open the lesson and look at the end of the address: `#/learn/uc7` has the id `uc7`. The file has these parts:

| Part | On the page |
|---|---|
| `=== known` | The table "You know / In Databricks" (only in the path) |
| `=== idea` | The idea. Keep it short, with a picture first |
| `=== steps` | Do it. Each step begins with `## `, and has the lines `Do:`, `Happens:`, `Where:`, and `Why:` |
| `=== more` | More about it. It stays closed (only in the path) |
| `=== code` | Read the code |
| `=== try` | Try it yourself |
| `=== questions` | Test yourself |

You can write `**bold**`, `` `code` ``, lists, tables, code blocks, links such as `[Lesson 5](#/learn/uc2)`, and pictures.

**The title, and the line below it:** `title` and `goal` in `content/lessons.json`. Write what the student does, and why.

**The notes on the right:** `content/notes.md`. Each page has a part, such as `=== catalog` or `=== sql`. This is a good place for the rules of your team, for example how you name tables.

A line such as `@folder volumes` shows the real folder on the computer. You can also write `data`, `tables`, `notebooks`, `queries`, `dashboards`, `jobs`, `pipelines`, `checkpoints`, or `history`. The list is in `places()` in `lab/explain.py`.

**The search** finds new words after the next restart.

## 5. A new lesson

A lesson is one entry in `content/lessons.json`, and one text file. Both must have the same id.

1. Add this entry to `content/lessons.json`, after the last lesson. Put a comma after the `}` of the lesson before it:

```json
{
 "id": "my-returns",
 "track": "Our own lessons",
 "title": "Find the most common reason for returns",
 "goal": "Load a small file, and count why customers send things back.",
 "mins": 10,
 "files": [
  {
   "name": "returns.csv",
   "text": "return_id,order_id,reason\n1,1,too small\n2,4,broken\n3,5,too small\n",
   "to": "workspace.shop_demo.returns_files"
  }
 ],
 "query": {
  "name": "my_returns",
  "sql": "CREATE OR REPLACE TABLE workspace.shop_demo.returns AS\nSELECT * FROM read_files('/Volumes/workspace/shop_demo/returns_files/',\n                         format => 'csv', header => true);\n\nSELECT reason, count(*) AS returns\nFROM workspace.shop_demo.returns\nGROUP BY reason\nORDER BY returns DESC;"
 },
 "checks": [
  {
   "label": "Two returns were too small",
   "sql": "SELECT count(*) FROM workspace.shop_demo.returns WHERE reason = 'too small'",
   "want": [[2]]
  }
 ]
}
```

2. Make the file `content/teach/my-returns.md`:

```markdown
=== idea
### Why do customers send things back?
Each return has a reason. If you count the reasons, you know what to repair first.
=== steps
## Put the file there
Do: Click **Put it there for me**.
Happens: `returns.csv` is in the volume `returns_files`.
Where: **Catalog**, `workspace`, `shop_demo`, `returns_files`.
Why: Code can only read files that are in a volume.
## Count the reasons
Do: Click **Open the query**, and then **Run**.
Happens: Two rows. `too small` is there twice, and `broken` once.
Where: **Catalog**, `workspace`, `shop_demo`, `returns`.
Why: `GROUP BY` makes one row for each reason.
=== code
## count(*)
Counts the rows of each group.
=== try
## Which orders were too small?
Add `WHERE reason = 'too small'`, and select `order_id`.
=== questions
## Why is the file in a volume?
Because Databricks can't see the files on your laptop.
```

3. Check that the JSON is right. It prints nothing if all is well, and the line of the mistake if not:

```bash
.venv/bin/python -c "import json; json.load(open('content/lessons.json', encoding='utf8'))"
```

4. Restart, and open **Learn**. A new `track` makes a new group at the end of the list.
5. Do the lesson yourself, and click **Check my work**.

More that a lesson can have:

| Field | What it does |
|---|---|
| `notebook` | A notebook in place of a query: `name`, `language` (`sql` or `python`), and `cells`, each with a `source`. Look at `uc7` |
| `needs` | What an earlier lesson must have made. It fills the box "Before you start". Look at `uc3` |
| `note` | A small line below the steps |
| `pipeline` | A pipeline. Look at `uc6` |

**A lesson is copied when a student opens it.** If you change the code of a lesson later, a notebook or query with the same name stays as it was. Delete it in **Workspace** or in the **SQL editor**, and open the lesson again.

## 6. The path

A lesson with a number `n` in `content/lessons.json` belongs to the path. The order in the file is the order on the page.

- **Take a lesson out:** remove its `n`. Move it behind the last lesson that has an `n`, and change its `track` to the group where it belongs.
- **Put a lesson in:** move it to its place between the others. Give it `n`, the `track` of its stage, and `pages`, the pages of the menu that it uses.
- Then count again, so that `n` goes 1, 2, 3, without a gap.

Some texts name a lesson by its number. Find them, and correct them:

```bash
grep -rnE "[Ll]essons? [0-9]" content README.md
```

The picture of the whole project (`static/img/path.svg`) also has the numbers.

Which lessons can go? Lessons 4, 5, 6, and 10 build on each other, and 11 and 13 need them. Lessons 7, 8, 9, 12, and 14 stand alone.

## 7. Pictures

The pictures are SVG files in `static/img`. An SVG file is text, so for one word you can open the file in an editor, and change it. For more, use a drawing program such as Inkscape or draw.io.

| Name | Where you see it |
|---|---|
| `path.svg` | The whole project, on **Learn** |
| `l-<id>.svg` | The lessons of the path |
| `n-<page>.svg` | The notes on the right |

To add your own picture, put it into `static/img`, and write this into a lesson or a note:

```markdown
![A short description for people who can't see the picture](/static/img/my-picture.png)
```

A width of 860 fits the lessons, and 300 fits the notes.

## 8. People and groups

In `lab/engine.py`, find `PEOPLE`:

```python
PEOPLE = {                       # who you can act as, and the groups they are in
    OWNER: ["admins", "support"],
    "ana (analyst)": ["analysts", "shop_readers"],
    "ben (builder)": ["shop_builders"],
}
```

Add a line for a new person, for example `"dia (finance)": ["finance"],`. After a restart, the name is in **Run as**, and you can give rights to the group: ``GRANT SELECT ON TABLE ... TO `finance` ``.

Don't rename or remove Ana, Ben, and their groups. Lesson 13 and some others use them.

## 9. Name and colors

- **Name:** `sim_bricks` is in `templates/index.html`, in the lines with `<title>` and `class="brand"`. Leave the line "Training mock. Not a Databricks product.", so that nobody takes it for the real product.
- **Colors:** the first line of `static/app.css`. `--accent` is the blue of links and buttons, and `--brick` is the color of the logo. The text on buttons is white, so choose a dark color.

## 10. Test your changes

With the second simulator from "Before you change something" running, and with **empty** data:

```bash
.venv/bin/python tests/test_lessons.py http://localhost:8051
```

It takes 2 to 3 minutes, does the lessons, and compares the numbers. It ends with `All passed`. If you changed a practice file or a check, the test may also have to change: some numbers are in `tests/test_lessons.py`.

For your own lesson, it checks only that the text has all its parts. Do the lesson by hand once.

## 11. Share it

- **With Git:** commit, and push. `data/` and `.venv/` stay on your computer, so each student starts with an empty simulator.
- **As a zip:** `git archive --format zip --output sim_bricks.zip HEAD`. It has only what you committed.
- **One computer for all:** the terminal shows a second address for others in your network. Everybody then shares the same tables, and can run code on that computer. See [Your network](IMPLEMENTATION.md#your-network).
- **Begin again before a class:** stop it, and delete the folder `data`. This deletes all tables, notebooks, and finished lessons.

## 12. The tutorial and the videos

`sim-bricks-tutorial.html`, its pictures, and the videos are made by separate scripts, which aren't in this folder. They don't change when you change a lesson. For one word, you can edit the HTML file. For more, keep in mind that they show the original lessons.

## Ideas for your team

1. **Your rules in the notes.** Names of tables, who may read Gold, and whom to ask. It takes ten minutes, and students see it on every page.
2. **One lesson with a file from your work,** anonymous and small. Section 5 is the pattern.
3. **A lesson about the last failure.** Put the broken code into a notebook, and let the students find the mistake. The lesson `debug` is made in this way.
4. **A shorter path for one group.** For SQL analysts, lessons 1, 2, 4, 5, 6, 10, and 13 are enough.
5. **Your people in Run as,** with the real names of your groups, before you teach permissions.
