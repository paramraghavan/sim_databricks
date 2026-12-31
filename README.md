# sim_bricks

Learn Databricks on your own computer, without an account. sim_bricks looks and works like a small Databricks workspace. It isn't a Databricks product, and it is only for teaching and training.

**It is for you if** you know Python, PySpark, or SQL, and Databricks is new for you. It covers the small part of Databricks that people use most of the time.

## Start

You need a Mac or Linux, Java 17 or 21, and Python 3.10 to 3.13.

```
./run.sh
```

Open http://localhost:8050. The first start downloads about 500 MB, once. Later starts take about 15 seconds, and need no internet. Press Ctrl+C to stop.

## Then follow the 14 lessons

On the page **Learn**, you build one small project, from a file to production. It takes about 3 hours.

| Step | Lessons | You use |
|---|---|---|
| Find your way | 1 to 3 | Workspace, Catalog, SQL editor, Compute, Query history |
| Bring data in | 4 and 5 | Ingest data, SQL editor |
| Clean and update it | 6 to 9 | SQL editor, Workspace, Catalog |
| Show it | 10 | Dashboards |
| Let it run by itself | 11 and 12 | Jobs, Pipelines |
| Take it to production | 13 and 14 | Catalog, Workspace |

That is all you need at first. When you want more:

- **A question?** Write it in the search box at the top. It also finds lessons that use other words than you.
- **Lost on a page?** Click **Notes**. The panel on the right explains the page, and keeps the steps of your lesson next to your work.
- **More topics?** 32 more lessons are in closed groups under the path, such as streaming, slow joins, and a refresher for interviews.
- **Pictures and videos?** Click **Tutorial**.

## Settings, and other questions

| I want to | Do this |
|---|---|
| Begin again with an empty simulator | Stop it, delete the folder `data`, and start again |
| Use another port | `PORT=8060 ./run.sh` |
| Open it from another computer | Both must be on the same network. Open the second address that the terminal shows. Give it only to people you trust: they can run code on your computer. See [Your network](IMPLEMENTATION.md#your-network) |
| Know what is real, and what is only rebuilt | See [Real or rebuilt](IMPLEMENTATION.md#real-or-rebuilt) |
| Change the samples, the lessons, the notes, or the look | See [customize_sim_bricks.md](customize_sim_bricks.md) |
| Understand or change the code | Read [IMPLEMENTATION.md](IMPLEMENTATION.md) |

Don't put it on a server, and don't open its port to the internet. It runs any code that you type.
