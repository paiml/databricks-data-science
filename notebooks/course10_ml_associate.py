# Databricks notebook source
# MAGIC %md
# MAGIC # Machine Learning Associate: demos
# MAGIC Made-up customers, written by the notebook itself. Setup 2 deletes and remakes the schema `ml_exam_demo`
# MAGIC and everything in it, so running it again is the reset. The last cell deletes the
# MAGIC endpoint. If your catalog is not `workspace`, replace that name everywhere. Every cell needs Databricks.

# COMMAND ----------

# MAGIC %pip install -q -U "mlflow[databricks]>=3" databricks-feature-engineering optuna scikit-learn

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# Setup 1: names and data, run in every new session
import random

import mlflow

SCHEMA = "workspace.ml_exam_demo"
MODEL = f"{SCHEMA}.churn"
FEATURES = f"{SCHEMA}.customer_features"
ENDPOINT = "ml-exam-demo"
mlflow.set_registry_uri("databricks-uc")
EXPERIMENT = mlflow.set_experiment("/Shared/ml_exam_demo").experiment_id


def customers():
    """400 made-up customers. New customers who spend a lot tend to leave; one in ten does the opposite."""
    dice = random.Random(7)
    rows = []
    for i in range(400):
        months, spend, plan = dice.randint(1, 60), dice.randint(5, 90), dice.choice(["basic", "plus"])
        leaves = (months < 20 and spend > 40) != (dice.random() < 0.1)
        rows.append((i, float(months), float(spend), plan, int(leaves)))
    return rows


people = spark.createDataFrame(customers(), "id INT, months DOUBLE, spend DOUBLE, plan STRING, churned INT")
table = people.toPandas()
X, y = table[["months", "spend"]], table["churned"]
print(len(table), "customers,", int(y.sum()), "left")

# COMMAND ----------

# Setup 2, once and as the reset: an empty schema
spark.sql(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
spark.sql(f"CREATE SCHEMA {SCHEMA}")

# COMMAND ----------

# 1.1.1 summary statistics
display(people.summary())

# COMMAND ----------

# 1.1.1 only the numbers you ask for
display(people.select("months", "spend").summary("count", "mean", "50%", "max"))

# COMMAND ----------

# 2.2.2 the pipeline: text to number, number to vector, then the model
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression
from pyspark.ml.feature import OneHotEncoder, StringIndexer, VectorAssembler

pipeline = Pipeline(
    stages=[
        StringIndexer(inputCol="plan", outputCol="plan_number"),
        OneHotEncoder(inputCols=["plan_number"], outputCols=["plan_vector"]),
        VectorAssembler(inputCols=["months", "spend", "plan_vector"], outputCol="features"),
        LogisticRegression(labelCol="churned"),
    ]
)

# COMMAND ----------

# 2.2.2 fit on the first 300, count the right answers on the last 100
fitted = pipeline.fit(people.where("id < 300"))
for stage in fitted.stages:
    print(type(stage).__name__)
right = fitted.transform(people.where("id >= 300")).where("prediction = churned").count()
print(right, "of 100 right")

# COMMAND ----------

# 2.5.2 one trial: three-fold accuracy of a tree. Spark workers run this
points, labels = X.values.tolist(), y.tolist()


def score(frames):
    from pyspark import TaskContext
    from sklearn.model_selection import cross_val_score
    from sklearn.tree import DecisionTreeClassifier

    for frame in frames:
        trees = [
            DecisionTreeClassifier(max_depth=d, criterion=c, random_state=0)
            for d, c in zip(frame["max_depth"], frame["criterion"], strict=True)
        ]
        frame["accuracy"] = [cross_val_score(tree, points, labels, cv=3).mean() for tree in trees]
        frame["task"] = TaskContext.get().partitionId()
        yield frame


# COMMAND ----------

# 2.5.2 the study: Optuna asks for four trials, Spark runs them side by side, Optuna hears the scores
import optuna

optuna.logging.set_verbosity(optuna.logging.WARNING)
study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(n_startup_trials=4, seed=0))
columns = "trial INT, max_depth INT, criterion STRING"
tasks = []
for _ in range(3):
    asked = [study.ask() for _ in range(4)]
    choices = [
        (t.number, t.suggest_int("max_depth", 1, 6), t.suggest_categorical("criterion", ["gini", "entropy"]))
        for t in asked
    ]
    spread = spark.createDataFrame(choices, columns).repartitionByRange(4, "trial")
    done = sorted(spread.mapInPandas(score, columns + ", accuracy DOUBLE, task INT").collect())
    for row in done:
        study.tell(row.trial, row.accuracy)
    tasks.append(len({row.task for row in done}))
print(len(study.trials), "trials, best", study.best_params, round(study.best_value, 3))
print("Spark tasks in each round:", tasks)

# COMMAND ----------

# 3.2.2 autologging: two models, no logging call for their settings
from sklearn.linear_model import LogisticRegression as Line
from sklearn.tree import DecisionTreeClassifier as Tree

mlflow.sklearn.autolog(log_models=False, silent=True)
for name, model in (("line", Line()), ("tree", Tree(max_depth=3, random_state=0))):
    with mlflow.start_run(run_name=name):
        model.fit(X[:300], y[:300])
        mlflow.log_metric("test_accuracy", model.score(X[300:], y[300:]))
mlflow.sklearn.autolog(disable=True)

# COMMAND ----------

# 3.2.2 what autologging wrote for the tree
client = mlflow.MlflowClient()
(tree_run,) = client.search_runs([EXPERIMENT], "attributes.run_name = 'tree'", max_results=1)
print(len(tree_run.data.params), "settings, max_depth =", tree_run.data.params["max_depth"])
print(sorted(tree_run.data.metrics))

# COMMAND ----------

# 3.2.3 the best run, by accuracy on the customers it has not seen
client = mlflow.MlflowClient()
newest = client.search_runs([EXPERIMENT], "metrics.test_accuracy > 0", max_results=2)
for run in sorted(newest, key=lambda r: -r.data.metrics["test_accuracy"]):
    print(run.info.run_name, run.data.metrics["test_accuracy"])

# COMMAND ----------

# 3.3.1 log a model, then register it under a three-part name
from mlflow.models import infer_signature
from sklearn.tree import DecisionTreeClassifier as Tree

tree = Tree(max_depth=3, random_state=0).fit(X[:300], y[:300])
with mlflow.start_run(run_name="to register") as run:
    logged = mlflow.sklearn.log_model(tree, name="model", signature=infer_signature(X, tree.predict(X)))
registry = mlflow.MlflowClient(registry_uri="databricks-uc")
registry.create_registered_model(MODEL)
version = registry.create_model_version(MODEL, source=logged.model_uri, run_id=run.info.run_id)
print(version.name, "version", version.version, version.status)

# COMMAND ----------

# Setup for 3.4: a feature table with 300 of the 400 customers
from databricks.feature_engineering import FeatureEngineeringClient, FeatureLookup

store = FeatureEngineeringClient()
spark.sql(f"DROP TABLE IF EXISTS {FEATURES}")
store.create_table(
    name=FEATURES, primary_keys=["id"], df=people.where("id < 300").select("id", "months"), description="made-up"
)
print(spark.table(FEATURES).count(), "rows")

# COMMAND ----------

# 3.4.2 write: rows with a known id are updated, new ids are added
store.write_table(name=FEATURES, df=people.select("id", "months"), mode="merge")
print(spark.table(FEATURES).count(), "rows")

# COMMAND ----------

# 3.4.3 the training set: `months` comes from the feature table, looked up by id
training = store.create_training_set(
    df=people.where("id < 300").select("id", "spend", "churned"),
    feature_lookups=[FeatureLookup(table_name=FEATURES, lookup_key="id")],
    label="churned",
    exclude_columns=["id"],
)
rows = training.load_df().toPandas()
print(list(rows.columns), len(rows))

# COMMAND ----------

# 3.4.3 train, then log the model together with its lookups
from sklearn.tree import DecisionTreeClassifier as Tree

tree = Tree(max_depth=3, random_state=0).fit(rows[["spend", "months"]], rows["churned"])
with mlflow.start_run(run_name="with lookup"):
    store.log_model(
        model=tree,
        artifact_path="model",
        flavor=mlflow.sklearn,
        training_set=training,
        registered_model_name=f"{SCHEMA}.churn_lookup",
    )

# COMMAND ----------

# 3.4.4 score: the input has no `months`, the model fetches it
new = people.where("id >= 300").select("id", "spend")
scored = store.score_batch(model_uri=f"models:/{SCHEMA}.churn_lookup/1", df=new)
print(new.columns, "->", scored.columns)
print(scored.count(), "scored,", int(scored.agg({"prediction": "sum"}).first()[0]), "expected to leave")

# COMMAND ----------

# Setup for 4.2.1 and 4.3.1: run in every new session, it changes nothing
from mlflow.deployments import get_deploy_client

serving = get_deploy_client("databricks")


def served(name):
    """One copy of the model, stopped when nobody calls it."""
    size = {"workload_size": "Small", "scale_to_zero_enabled": True}
    return {"name": name, "entity_name": MODEL, "entity_version": "1", **size}


# COMMAND ----------

# 4.2.1 an endpoint for version 1. It takes some minutes to start
made = serving.create_endpoint(config={"name": ENDPOINT, "config": {"served_entities": [served("champion")]}})
print(made["name"], made["state"]["ready"])

# COMMAND ----------

# 4.2.1 is it ready? Run this again until it says READY
state = serving.get_endpoint(ENDPOINT)["state"]
print(state["ready"], state["config_update"])

# COMMAND ----------

# 4.3.1 a live request: two customers, two answers
question = {"dataframe_records": [{"months": 5.0, "spend": 80.0}, {"months": 50.0, "spend": 80.0}]}
print(serving.predict(endpoint=ENDPOINT, inputs=question)["predictions"])

# COMMAND ----------

# 4.3.1 split the traffic: nine requests in ten to one copy, the rest to the other
routes = [("champion", 90), ("challenger", 10)]
changed = serving.update_endpoint_config(
    endpoint=ENDPOINT,
    config={
        "served_entities": [served(name) for name, _ in routes],
        "traffic_config": {"routes": [{"served_model_name": n, "traffic_percentage": p} for n, p in routes]},
    },
)
print(changed["state"]["config_update"])

# COMMAND ----------

# 4.3.1 the split in use. Wait until 4.2.1 says READY NOT_UPDATING
for route in serving.get_endpoint(ENDPOINT)["config"]["traffic_config"]["routes"]:
    print(route["served_model_name"], route["traffic_percentage"])

# COMMAND ----------

# Reset for 4.2.1 and 4.3.1: delete the endpoint
from mlflow.deployments import get_deploy_client

get_deploy_client("databricks").delete_endpoint(ENDPOINT)
