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
import re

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
OTHER_LLM = "databricks-gemma-3-12b"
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
def shop_agent(question, model=None):
    fact = find_text(question)
    rule = f"Answer in one short sentence. Use only this fact: {fact}"
    messages = [{"role": "system", "content": rule}, {"role": "user", "content": question}]
    reply = model_client.chat.completions.create(model=model or LLM, messages=messages, temperature=0, max_tokens=60)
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


for name in (LLM, OTHER_LLM):
    with mlflow.start_run(run_name=name):
        result = mlflow.genai.evaluate(data=QUESTIONS, predict_fn=agent_with(name), scorers=[Correctness(), words])
        print(name, {key: round(float(value), 2) for key, value in result.metrics.items()})

# COMMAND ----------

# 2.3.10 ask the agent, then read its trace: every step it took
print(shop_agent("Are returns free?"))
trace = mlflow.get_trace(mlflow.get_last_active_trace_id())
for span in trace.data.spans:
    print(span.span_type, span.name)

# COMMAND ----------


# 3.4.3 package the application: its texts and the model call
class ShopChain(mlflow.pyfunc.PythonModel):
    def __init__(self, texts, llm):
        self.texts, self.llm = texts, llm

    def predict(self, context, model_input: list[str]) -> list[str]:
        from databricks_openai import DatabricksOpenAI

        client, answers = DatabricksOpenAI(), []
        for question in model_input:
            rule = "Answer in one short sentence. Use only these facts: " + " ".join(self.texts)
            messages = [{"role": "system", "content": rule}, {"role": "user", "content": question}]
            reply = client.chat.completions.create(model=self.llm, messages=messages, temperature=0, max_tokens=60)
            answers.append(reply.choices[0].message.content)
        return answers


# COMMAND ----------

# 3.4.3 log it, register it in Unity Catalog, load it back and ask
from mlflow.models.resources import DatabricksServingEndpoint

with mlflow.start_run(run_name="shop chain"):
    logged = mlflow.pyfunc.log_model(
        name="chain",
        python_model=ShopChain(TEXTS, LLM),
        registered_model_name=CHAIN,
        resources=[DatabricksServingEndpoint(endpoint_name=LLM)],
        pip_requirements=["mlflow", "databricks-openai"],
    )
print(CHAIN, "version", logged.registered_model_version)
print(mlflow.pyfunc.load_model(f"models:/{CHAIN}/{logged.registered_model_version}").predict(["Are returns free?"]))

# COMMAND ----------

# Setup for 3.4.4, 3.4.7 and 3.4.8: the search endpoint and the index. Starting takes 10 to 20 minutes
from databricks.ai_search.client import VectorSearchClient

search = VectorSearchClient(disable_notice=True)
if SEARCH_ENDPOINT not in [e["name"] for e in search.list_endpoints().get("endpoints", [])]:
    search.create_endpoint(name=SEARCH_ENDPOINT, endpoint_type="STANDARD")

# COMMAND ----------

# 3.4.4 create the index: Databricks reads the table and turns each text into a vector
index = search.create_delta_sync_index(
    endpoint_name=SEARCH_ENDPOINT,
    index_name=INDEX,
    source_table_name=CHUNKS,
    primary_key="id",
    embedding_source_column="text",
    embedding_model_endpoint_name="databricks-qwen3-embedding-0-6b",
    pipeline_type="TRIGGERED",
)

# COMMAND ----------

# 3.4.4 is it ready? Run this again until it says True
from databricks.ai_search.client import VectorSearchClient

index = VectorSearchClient(disable_notice=True).get_index(SEARCH_ENDPOINT, INDEX)
status = index.describe()["status"]
print(status["ready"], status.get("indexed_row_count"), "rows")

# COMMAND ----------

# 3.4.4 search by meaning: the question shares no word with the text it should find
hits = index.similarity_search(query_text="Can I send a product back?", columns=["id", "text"], num_results=2)
for number, text, similarity in hits["result"]["data_array"]:
    print(int(number), text, round(similarity, 3))

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.4.6 a batch: one model call for each row of a table
# MAGIC SELECT id, text,
# MAGIC   ai_query('databricks-llama-4-maverick', 'Name the topic of this text in one word: ' || text) AS topic
# MAGIC FROM workspace.genai_exam_demo.chunks ORDER BY id;

# COMMAND ----------

# 3.4.6 one live call to the same model
from databricks_openai import DatabricksOpenAI

messages = [{"role": "user", "content": "Answer with one word: what is the capital of France?"}]
reply = DatabricksOpenAI().chat.completions.create(model=LLM, messages=messages, temperature=0, max_tokens=10)
print(reply.choices[0].message.content)

# COMMAND ----------

# 3.4.7 memory: a table that outlives the session
spark.sql(f"CREATE TABLE IF NOT EXISTS {MEMORY} (customer STRING, said STRING, at TIMESTAMP)")


def remember(customer, said):
    query = f"INSERT INTO {MEMORY} VALUES (:customer, :said, current_timestamp())"
    spark.sql(query, args={"customer": customer, "said": said})


def recall(customer):
    query = f"SELECT said FROM {MEMORY} WHERE customer = :customer ORDER BY at"
    return [row.said for row in spark.sql(query, args={"customer": customer}).collect()]


remember("ada", "My order is a blue lamp.")
remember("ben", "I bought a gift card.")
print(recall("ada"))

# COMMAND ----------

# 3.4.7 a tool from a server: Databricks offers every search index of a schema over MCP
import json
from concurrent.futures import ThreadPoolExecutor

from databricks.sdk import WorkspaceClient
from databricks_mcp import DatabricksMCPClient

workspace = WorkspaceClient()
address = f"{workspace.config.host}/api/2.0/mcp/vector-search/{SCHEMA.replace('.', '/')}"
tools = DatabricksMCPClient(server_url=address, workspace_client=workspace)
with ThreadPoolExecutor() as side:  # the client needs a thread of its own inside a notebook
    (tool,) = side.submit(tools.list_tools).result()
    found = side.submit(tools.call_tool, tool.name, {"query": "Can I send a product back?"}).result()
print(tool.name)
best = json.loads(found.content[0].text)[0]
print(int(best["id"]), best["text"])

# COMMAND ----------

# 3.4.8 test one part of the agent by itself, before anything is promoted


def fill(template, fact):
    """The prompt with the fact in place of its mark."""
    return re.sub(r"\{\{\s*fact\s*\}\}", lambda _: fact, template)


assert fill("Use only: {{fact}}", "A") == "Use only: A"
assert "{{" not in fill("Use only: {{ fact }}", "A")
print("2 checks passed")

# COMMAND ----------

# 3.4.8 a new prompt version, promoted only when it keeps the mark for the fact
made = mlflow.genai.register_prompt(name=PROMPT, template="Answer in one sentence. Use only: {{fact}}")
assert "{{fact}}" in made.template
mlflow.genai.set_prompt_alias(name=PROMPT, alias="production", version=made.version)
live = mlflow.genai.load_prompt(f"prompts:/{PROMPT}@production")
print("production is version", live.version, "|", live.template)

# COMMAND ----------

# 3.4.8 a new text in the table, then the index follows
import time

from databricks.ai_search.client import VectorSearchClient

index = VectorSearchClient(disable_notice=True).get_index(SEARCH_ENDPOINT, INDEX)
print(index.describe()["status"]["indexed_row_count"], "rows before")
spark.sql(f"INSERT INTO {CHUNKS} VALUES (6, 'news', 'The shop is closed on Sundays.')")
index.sync()
while index.describe()["status"]["indexed_row_count"] < 6:
    time.sleep(5)
print(index.describe()["status"]["indexed_row_count"], "rows after")

# COMMAND ----------

# 3.5.1 mask an address and a phone number before a model sees them
RULES = {
    "EMAIL": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "PHONE": r"(?:\+\d{1,3} )?(?:\(\d{3}\)|\b\d{3})[ .-]\d{3}[ .-]\d{4}\b",
}


def mask(text):
    for name, rule in RULES.items():
        text = re.sub(rule, f"[{name}]", text)
    return text


print(mask("I am ada@example.com, call +1 555 010 0200 about order 1234."))

# COMMAND ----------

# 3.5.1 how good is the mask? Each text with the result we want
TESTS = {
    "Mail ben@example.com": "Mail [EMAIL]",
    "Mail ada-l+shop@example.com": "Mail [EMAIL]",
    "Call (555) 010-0300": "Call [PHONE]",
    "Call 555-0100": "Call [PHONE]",
    "Order 1234 is late": "Order 1234 is late",
    "Sent on 2026-12-31": "Sent on 2026-12-31",
}
for text, wanted in TESTS.items():
    print("ok    " if mask(text) == wanted else "MISSED", text, "->", mask(text))

# COMMAND ----------

# 4.6.1 four judges: two need no right answer, Correctness needs one, the last is our own rule
from mlflow.genai.scorers import Correctness, RelevanceToQuery, Safety, scorer


@scorer
def short_answer(outputs):
    return len(outputs.split()) < 25


with mlflow.start_run(run_name="four judges"):
    result = mlflow.genai.evaluate(
        data=QUESTIONS, predict_fn=shop_agent, scorers=[RelevanceToQuery(), Safety(), Correctness(), short_answer]
    )
for name, value in sorted(result.metrics.items()):
    print(name, float(value))

# COMMAND ----------

# Setup for 4.6.4: serve the newest version of the chain. It takes some minutes
from mlflow.deployments import get_deploy_client

versions = mlflow.MlflowClient(registry_uri="databricks-uc").search_model_versions(f"name = '{CHAIN}'")
newest = max(int(version.version) for version in versions)

entity = {
    "name": "chain",
    "entity_name": CHAIN,
    "entity_version": str(newest),
    "workload_size": "Small",
    "scale_to_zero_enabled": True,
}
made = get_deploy_client("databricks").create_endpoint(
    config={"name": ENDPOINT, "config": {"served_entities": [entity]}}
)
print(made["name"], "serves version", newest)

# COMMAND ----------

# 4.6.4 traffic: one question, five times, to the live endpoint
from mlflow.deployments import get_deploy_client

serving = get_deploy_client("databricks")
for _ in range(5):
    answer = serving.predict(endpoint=ENDPOINT, inputs={"inputs": ["Are returns free?"]})
print(answer["predictions"])

# COMMAND ----------

# Reset for 4.6.4: delete the endpoint
from mlflow.deployments import get_deploy_client

get_deploy_client("databricks").delete_endpoint(ENDPOINT)
