=== idea
### Why test?
You change one line in a cleaning rule. Does everything else still work? Without a test, you find out when somebody calls because of a wrong report. With a test, you know after two seconds.

### What can be tested?
You can't test a notebook of 300 lines that reads a table, changes it, and writes it. But you can test a **function** that gets a DataFrame and returns a DataFrame:

```
read a table   ->   clean_status(df)   ->   write a table
                    ^^^^^^^^^^^^^^^^
                    only the rule, no reading and no writing
```

So the most important step comes before the test: take the rules out of the notebook, and put them into functions. Then the function doesn't know whether it gets a million real rows, or two invented ones.

### The three parts of a test

| Part | Question |
|---|---|
| **Given** | Which rows go in? |
| **When** | Which function runs? |
| **Then** | Which rows should come out? |

### Small and nasty
A test needs few rows, but the nasty ones: a missing value, spaces, a duplicate, a zero, a date at the end of the month. Each time you find a bug in real data, add its row to the test. Then the same bug never comes back.

### Tests of code, and checks of data

| | Test | Data check |
|---|---|---|
| Question | Is my rule right? | Is today's data all right? |
| Data | Invented, always the same | Real, different every day |
| When | Before you change the job | In every run, at the end |

You need both. A perfect rule doesn't help if the file is empty. Lesson 11 has a data check.
=== steps
## Write the rule
Do: Click **Open the notebook**, and run the first code cell.
Happens: There is no output. The function is known now.
Why: The function reads nothing and writes nothing. That is why it can be tested.
## Test it
Do: Run the next cell.
Happens: `The test passed`. You may also see a grey warning about `PYARROW_IGNORE_TIMEZONE`. It does no harm.
Why: Two rows for the two cases: spaces with capitals, and a missing value.
## Break the rule
Do: Run the next cell. It defines the function again, but somebody has removed `trim`.
Happens: No output, and no error.
Why: This is how mistakes come in: the code runs, and nobody sees that it is wrong.
## Run the test again
Do: Go up to the cell with `The test passed`, and run it again.
Happens: `DIFFERENT_ROWS`. The real status is `' paid '` with spaces, and the expected one is `'paid'`.
Why: The test has found the mistake, and shows the difference. Run the first cell again to get the right function back. Then the test passes.
=== code
## def clean_status(df: DataFrame) -> DataFrame
The words after the colon and the arrow are **type hints**: a DataFrame goes in, and a DataFrame comes out. Python doesn't check them. They help the people who read the code.
## assertDataFrameEqual(actual, expected)
Compares the columns, the types, and the rows. The order of the rows doesn't matter, unless you ask for it. It belongs to PySpark, so you don't have to install anything.
## In a real project
The functions are in a Python file, such as `rules.py`, and the tests are in `test_rules.py`. The program `pytest` finds and runs them all. Many teams let this happen automatically with each change in Git, so that a broken rule never gets to the real job.
=== try
## Test a rule for money
Add a cell at the end of the notebook:
```python
def only_paid(df):
    return df.where("status = 'paid' AND amount > 0")

given = spark.createDataFrame(
    [(1, "paid", 10), (2, "paid", 0), (3, "open", 5), (4, None, 5)],
    "order_id INT, status STRING, amount INT")
expected = spark.createDataFrame([(1, "paid", 10)], "order_id INT, status STRING, amount INT")

assertDataFrameEqual(only_paid(given), expected)
print("The test passed")
```
Now change `> 0` to `>= 0`, and look at the message.
=== questions
## Why do you put a rule into a function?
So that you can give it a few invented rows, and check the result.
## Which rows belong in a test?
The nasty ones: missing values, spaces, duplicates, zero, and each row that once caused a bug.
## Does a test replace the check at the end of a job?
No. The test checks the code, and the check looks at the data of today.
