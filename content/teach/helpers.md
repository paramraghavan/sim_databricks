=== idea
### The same notebook, other values
A good notebook doesn't have the city `Austin` or the month `March` in the middle of the code. It asks for them. In Databricks, the fields at the top of a notebook are called **widgets**. When you work by hand, you fill them yourself. When a job runs the notebook, the **parameters** of the job fill them. The code stays the same.

### Secrets
To connect to a database, you need a password. Never write it into a notebook. A notebook is shared, copied, and saved in Git, and its old versions are kept. One look into the history is enough to find the password again.

Instead, an administrator saves it as a **secret**:

| Part | Example |
|---|---|
| **Scope**: a group of secrets, with permissions | `training` |
| **Key**: the name of one secret | `api_token` |
| **Value** | You can use it, but not see it |

If you print a secret, you see `[REDACTED]`. This protects you against accidents. It isn't a wall: whoever may use a secret can find ways to read it. So give the right to a scope only to those who need it.

### dbutils
`dbutils` is a small toolbox that every Databricks notebook has:

| Tool | For |
|---|---|
| `dbutils.widgets` | Input fields |
| `dbutils.secrets` | Passwords |
| `dbutils.fs` | Files and folders: list, copy, delete |
| `dbutils.jobs.taskValues` | Pass a small value to the next task of a job |
| `dbutils.notebook` | Run another notebook, or stop this one with a result |

It exists only on Databricks. A Python program that should also run elsewhere shouldn't use it in the middle of its logic. Read the values at the beginning, and give them to your functions as arguments.
=== steps
## Save a practice secret
Do: Click **Compute**. Under **Practice secrets**, write `training` as the scope, `api_token` as the key, and `abc-123` as the value. Click **Save**.
Happens: `training/api_token` is in the list.
Where: The page **Compute**. In real Databricks there is no such field. An administrator uses the command line for it.
Why: The third code cell of the notebook needs this secret. The lab stores it as plain text, so never write a real password here.
## Make the input fields
Do: Click **Open the notebook**, and run the first code cell.
Happens: Two fields appear at the top, and the text `City: Austin`.
Why: The second value, `Austin`, is the default. It is used until somebody changes it.
## Use them in SQL
Do: Change **City** at the top to `Denver`. Run the next cell.
Happens: One row, with Denver and small.
Why: In SQL, a colon marks a parameter: `:city`. It is always a value. Nobody can put a piece of SQL into it.
## Read the secret
Do: Run the next cell.
Happens: `The secret is [REDACTED]`, and the length 7.
Why: The code has the real value. Only the output hides it. If you get an error that the secret doesn't exist, do the first step.
## Work with files
Do: Run the last two code cells.
Happens: A text file is written, listed, and read.
Where: **Catalog**, `workspace`, `helper_lab`, `files`.
Why: `dbutils.fs` is good for small things: a look into a folder, or a test file. For data, use Spark.
=== code
## widgets.text and widgets.dropdown
The arguments are: name, default, choices (only for a list), and label. The name is for the code, and the label is for people.
## widgets.get("city")
Always returns **text**, also for numbers. For a number, write `int(dbutils.widgets.get("year"))`.
## dbutils.fs.put(path, text, True)
The last argument means: replace the file if it is there. Without it, a second run fails.
=== try
## Normal Python can use the path, too
Add a cell at the end of the notebook:
```python
with open("/Volumes/workspace/helper_lab/files/note.txt") as f:
    print(f.read())
```
A volume looks like a normal folder for Python. So libraries that know nothing about Databricks can read from it.
## A widget and a filter
```python
dbutils.widgets.text("low", "20")
low = float(dbutils.widgets.get("low"))
display(spark.table("samples.nyctaxi.trips").where(f"fare_amount > {low}").limit(5))
```
`float(...)` does two things here: it makes a number, and it stops everything that isn't one.
=== questions
## Who fills the widgets when a job runs the notebook?
The parameters of the job.
## Why don't you write a password into a notebook?
Notebooks are shared, and their old versions are kept.
## What does print(secret) show?
`[REDACTED]`. But a person who may use the secret can still find a way to read it.
