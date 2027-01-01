# Generative AI Engineer Associate: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author: the cells gave the output in
`expected/course11_databricks.txt`. The tests check the texts and the agent's tool in plain Python. They call no model.

Notebook: `notebooks/course11_genai_associate.py`. The shop and its five help texts are made up and written by the notebook.

**A language model can answer differently next time**, and Databricks retires models: `databricks-meta-llama-3-1-8b-instruct` was
still in the list but no longer answered. If a call says "deprecated", put a current model name in `LLM` or
`OTHER_LLM` in Setup 1.

## Set up once

1. Import the notebook and attach serverless compute. If your catalog is not called `workspace`, replace that name everywhere.
2. Run the cells above lesson 1.2.1 from top to bottom. The install takes about 40 seconds and restarts Python.
   **Setup 2 deletes the schema `genai_exam_demo` and everything in it**, then makes it again. The MLflow experiment
   `/Shared/genai_exam_demo` stays.
3. In a new session, run the install, the restart and Setup 1 again.

Before any recording: the browser shows no email address, workspace address or token. MLflow pages and links show them.
The cells that log a model or a prompt (3.4.3 and 3.4.8) print links with the workspace address.

## Demos

### 1.2.1 Source documents and content extraction
Two cells: `pypdf` reads a PDF, Beautiful Soup reads a web page.
**Check:** three sentences from the PDF, two from the page. The menu "Home | Cart" is not there.
**Reset:** none; the cells only read.

### 1.2.4 Writing chunks to Unity Catalog
Run 1.2.1 first. One cell: each line becomes a chunk with an id and its source, then a Delta table.
**Check:** five rows, three from `policy.pdf` and two from `help.html`.
**Reset:** none; the cell replaces the table.

### 2.3.9 Best model from experiment metrics
Run the cell "Setup for 2.3 and 4.6.1" first. One cell asks two models the same three questions. Then in the pages:
1. Open Experiments, choose All, then `genai_exam_demo`.
2. Open Evaluation runs. Each run of a model is one row, with its scores in columns.

**Check:** both models are right on all three. Llama used 4.67 words on average and Gemma 5.33, so the shorter one wins a tie.
**Say so:** three questions are too few to choose a model for real work.
**Reset:** none; each run of the cell adds two runs.

### 2.3.10 MLflow and Agent Framework for agents
Run the cell "Setup for 2.3 and 4.6.1" first. One cell: a question, the answer, and the trace.
**Check:** the answer says 30 days. The trace has three steps: the agent, its tool, and the model call.
**Say so:** this agent is a plain Python function traced with MLflow. It does not use Agent Framework classes.
**Reset:** none; each run adds a trace.

### 3.4.3 Register to Unity Catalog with MLflow
Two cells: the application as one class, then log it, register it, load it back and ask it a question.
**Check:** `shop_chain version 1`, and an answer that says 30 days.
**Say so:** this small application sends all five texts with every question. It does not search; lesson 3.4.4 does.
**Reset:** none; each run adds a version. Setup 2 starts at 1 again.

### 3.4.4 Create and query a Vector Search index
Run 1.2.1 and 1.2.4 first, then the cell "Setup for 3.4.4, 3.4.7 and 3.4.8". Three cells: create the index, wait, search.
**Do this before the recording:** our first index on a new search endpoint took between 10 and 20 minutes. Free Edition allows one
search endpoint.
**Check:** `True 5 rows`. The question "Can I send a product back?" finds the text about returns first, 0.473 against 0.43 for the
next one. The two scores are close: with five texts, look at the order, not at the numbers. After 3.4.8 the second
hit is the new text.
**Reset:** run Setup 2, then 1.2.1 and 1.2.4. With the search endpoint still
running, the new index was ready in under a minute.

### 3.4.6 Serve an LLM app on Foundation Model APIs
Run 1.2.1 and 1.2.4 first. Two cells: `ai_query` calls the model once for each row, then one live call.
SQL cannot read `LLM`: if you change it in Setup 1, change the name in the SQL cell too.
**Check:** five topics, one word each, then `Paris`. The words can differ next time.
**Not shown:** a Databricks App in front of the model. We did not make one.
**Reset:** none; nothing is saved.

### 3.4.7 Persistent datastore for agent memory
The second cell needs the index from 3.4.4. Two cells: a table that remembers what each customer said, then a search tool that
Databricks offers over MCP.
**Check:** only Ada's sentence comes back. The tool is `workspace__genai_exam_demo__chunks_index`, and its first hit is the text
about returns.
**Say so:** Databricks also has Lakebase, a Postgres database, for this. A table is enough here, and slower for each call.
**Reset:** run `DROP TABLE workspace.genai_exam_demo.memory` in a SQL cell. Without it, a second run remembers each sentence twice.

### 3.4.8 CI/CD for indexes, prompts and agents
Run the cell "Setup for 2.3 and 4.6.1" first. The last cell needs the index from 3.4.4. Three cells: test the agent's tool, promote
a prompt version, add a text and sync the index.
**Check:** 2 checks passed; `production is version 1`; 5 rows before and 6 in the index. The sync took about 40 seconds.
**Reset:** none needed; each run adds one prompt version and one text, so the numbers grow by one.

### 3.5.1 Masking as guardrails
Two cells, plain Python: mask an address and a phone number, then try the mask on six texts
and compare with the result we want.
**Check:** `[EMAIL]` and `[PHONE]` replace the private parts and the order number stays. Five of six texts are right (`True`). The date is
not taken for a phone number, but `555-0100` is missed: the rule wants ten digits with a space,
dot or hyphen between the groups.
**Say so:** every rule misses something. A real test needs many more texts.
**Reset:** none; nothing is saved.

### 4.6.1 Evaluating agents with MLflow
Run the cell "Setup for 2.3 and 4.6.1" first. One cell: three built-in judges and one rule of our own.
**Check:** four scores, all 1.0. `Correctness` is the only judge here that needs the right answer.
**Reset:** none; each run adds an MLflow run.

### 4.6.4 Monitoring a live endpoint
Run 3.4.3 first, then the cell "Setup for 4.6.4", and wait until its page under Serving says Ready; ours
took under two minutes. One cell sends the same question five times. If nobody used the endpoint for a while, it has stopped, and
the first answer can take about a minute. Then in the pages:
1. Open Serving, then the endpoint. Overview shows Availability, Requests, Latency and Errors; the tab Metrics has the charts.
   **This page shows the workspace address: hide it in a recording.**
2. Open Experiments, choose All, then `genai_exam_demo`. Overview counts the traces and errors of the agent in the notebook.

**Check:** the answer says 30 days; Requests has grown by 5 and Errors is 0.0%.
**Say so:** inference tables, which keep every question and answer, do not work here: Free Edition refused one for our endpoint.
**How we checked it:** the cells on this endpoint, the pages on one with another name. Free Edition has room
for about two small copies of a model in all, so delete the endpoint of the Machine Learning course first.
**Reset:** run the last cell, which deletes the endpoint.
