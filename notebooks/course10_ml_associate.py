# Databricks notebook source
# MAGIC %md
# MAGIC # Machine Learning Associate: demos
# MAGIC Made-up customers, written by the notebook itself. Setup 2 deletes and remakes the schema `ml_exam_demo`
# MAGIC and everything in it, so running it again is the reset. If your catalog is not `workspace`, replace
# MAGIC that name everywhere. Every cell needs Databricks.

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
