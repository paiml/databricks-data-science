# Databricks notebook source
# MAGIC %md
# MAGIC # Generative AI Engineer Associate: demos
# MAGIC A made-up shop with five help texts, written by the notebook itself. Setup 2 deletes and remakes the schema
# MAGIC `genai_exam_demo`, with its tables, files, models and prompts, so running it again is the reset. If your catalog
# MAGIC is not `workspace`, replace that name everywhere. Answers of a language model can differ from run to run.

# COMMAND ----------

# MAGIC %pip install -q -U "mlflow[databricks]>=3" databricks-openai databricks-ai-search databricks-mcp
# MAGIC %pip install -q pypdf fpdf2 beautifulsoup4

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# Setup 1: names and texts, run in every new session

import mlflow

SCHEMA = "workspace.genai_exam_demo"
CHUNKS = f"{SCHEMA}.chunks"
INDEX = f"{SCHEMA}.chunks_index"
MEMORY = f"{SCHEMA}.memory"
PROMPT = f"{SCHEMA}.shop_prompt"
CHAIN = f"{SCHEMA}.shop_chain"
FILES = "/Volumes/workspace/genai_exam_demo/docs"
SEARCH_ENDPOINT = "genai-exam-search"
ENDPOINT = "genai-exam-demo"
LLM = "databricks-llama-4-maverick"
TEXTS = [
    "Returns are free for 30 days.",
    "Shipping takes two days.",
    "The warranty lasts two years.",
    "Support answers on weekdays.",
    "Gift cards never expire.",
]
mlflow.set_registry_uri("databricks-uc")
EXPERIMENT = mlflow.set_experiment("/Shared/genai_exam_demo").experiment_id

# COMMAND ----------

# Setup 2, once and as the reset: an empty schema and two source files
from fpdf import FPDF

spark.sql(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
spark.sql(f"CREATE SCHEMA {SCHEMA}")
spark.sql(f"CREATE VOLUME {SCHEMA}.docs")
page = FPDF()
page.add_page()
page.set_font("Helvetica", size=14)
for text in TEXTS[:3]:
    page.cell(0, 10, text, new_x="LMARGIN", new_y="NEXT")
with open(f"{FILES}/policy.pdf", "wb") as file:
    file.write(bytes(page.output()))
with open(f"{FILES}/help.html", "w") as file:
    file.write(f"<html><nav>Home | Cart</nav><p>{TEXTS[3]}</p><p>{TEXTS[4]}</p></html>")

# COMMAND ----------

# 1.2.1 a PDF: pypdf reads its text
from pypdf import PdfReader

pdf_text = PdfReader(f"{FILES}/policy.pdf").pages[0].extract_text()
print(pdf_text)

# COMMAND ----------

# 1.2.1 a web page: Beautiful Soup keeps the paragraphs and leaves the menu
from bs4 import BeautifulSoup

with open(f"{FILES}/help.html") as file:
    soup = BeautifulSoup(file, "html.parser")
html_text = "\n".join(p.get_text() for p in soup.find_all("p"))
print(html_text)

# COMMAND ----------

# 1.2.4 one chunk for each line, with an id and its source, into a Delta table
found = [("policy.pdf", line) for line in pdf_text.splitlines()] + [
    ("help.html", line) for line in html_text.splitlines()
]
rows = [(i, source, text.strip()) for i, (source, text) in enumerate(found, start=1)]
frame = spark.createDataFrame(rows, "id BIGINT, source STRING, text STRING")
frame.write.mode("overwrite").option("delta.enableChangeDataFeed", "true").saveAsTable(CHUNKS)
display(spark.table(CHUNKS).orderBy("id"))

# COMMAND ----------

# Setup for 2.3 and 4.6.1: a small agent. One tool finds a text, one model answers from it
from databricks_openai import DatabricksOpenAI

mlflow.openai.autolog()
model_client = DatabricksOpenAI()
QUESTIONS = [
    {"inputs": {"question": "How long does shipping take?"}, "expectations": {"expected_facts": ["two days"]}},
    {"inputs": {"question": "Are returns free?"}, "expectations": {"expected_facts": ["free for 30 days"]}},
    {"inputs": {"question": "When does my gift card expire?"}, "expectations": {"expected_facts": ["never"]}},
]
STOP = {"the", "is", "a", "i", "can", "do", "how", "long", "does", "for", "my", "what", "when", "are", "to"}


@mlflow.trace(span_type="TOOL")
def find_text(question):
    """The help text that shares the most words with the question."""
    asked = {word.strip("?.,").lower()[:6] for word in question.split()} - STOP
    return max(TEXTS, key=lambda text: len(asked & {word.strip("?.,").lower()[:6] for word in text.split()}))


@mlflow.trace(span_type="AGENT")
def shop_agent(question, model=LLM):
    fact = find_text(question)
    rule = f"Answer in one short sentence. Use only this fact: {fact}"
    messages = [{"role": "system", "content": rule}, {"role": "user", "content": question}]
    reply = model_client.chat.completions.create(model=model, messages=messages, temperature=0, max_tokens=60)
    return reply.choices[0].message.content


# COMMAND ----------

# 2.3.9 the same three questions to two models, one MLflow run for each
from mlflow.genai.scorers import Correctness, scorer


@scorer
def words(outputs):
    return len(outputs.split())


def agent_with(model):
    """The agent, answering with one given model."""
    return lambda question: shop_agent(question, model)


for name in (LLM, "databricks-gemma-3-12b"):
    with mlflow.start_run(run_name=name):
        result = mlflow.genai.evaluate(data=QUESTIONS, predict_fn=agent_with(name), scorers=[Correctness(), words])
        print(name, {key: round(float(value), 2) for key, value in result.metrics.items()})

# COMMAND ----------

# 2.3.10 ask the agent, then read its trace: every step it took
print(shop_agent("Are returns free?"))
trace = mlflow.get_trace(mlflow.get_last_active_trace_id())
for span in trace.data.spans:
    print(span.span_type, span.name)
