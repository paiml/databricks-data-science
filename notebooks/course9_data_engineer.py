# Databricks notebook source
# MAGIC %md
# MAGIC # Data Engineer Associate: demos
# MAGIC Small made-up data, written by the notebook itself. The first code cell deletes and remakes the schema
# MAGIC `de_exam_demo`, so running it again is the reset for every lesson. If your catalog is not `workspace`,
# MAGIC replace that name everywhere.

# COMMAND ----------

# Setup, Databricks only: start from an empty schema and volume
spark.sql("DROP SCHEMA IF EXISTS workspace.de_exam_demo CASCADE")
spark.sql("CREATE SCHEMA workspace.de_exam_demo")
spark.sql("CREATE VOLUME workspace.de_exam_demo.raw")
spark.sql("USE workspace.de_exam_demo")

# COMMAND ----------

RAW = "/Volumes/workspace/de_exam_demo/raw"


def write_orders(first, last):
    """One CSV file of orders, added to the orders folder."""
    rows = [(i, i + 0.5) for i in range(first, last + 1)]
    frame = spark.createDataFrame(rows, "order_id INT, amount DOUBLE").coalesce(1)
    frame.write.mode("append").option("header", True).csv(f"{RAW}/orders")


# COMMAND ----------

# 1.2.2 two files with 50 orders each (Databricks only)
write_orders(1, 50)
write_orders(51, 100)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 an empty target table (Databricks only)
# MAGIC CREATE TABLE workspace.de_exam_demo.orders (order_id INT, amount DOUBLE);

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 first run: both files (Databricks only)
# MAGIC COPY INTO workspace.de_exam_demo.orders
# MAGIC FROM '/Volumes/workspace/de_exam_demo/raw/orders'
# MAGIC FILEFORMAT = CSV
# MAGIC FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true');

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 count: 100 (Databricks only)
# MAGIC SELECT COUNT(*) AS orders FROM workspace.de_exam_demo.orders;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 second run: no new file (Databricks only)
# MAGIC COPY INTO workspace.de_exam_demo.orders
# MAGIC FROM '/Volumes/workspace/de_exam_demo/raw/orders'
# MAGIC FILEFORMAT = CSV
# MAGIC FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true');

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 count: still 100 (Databricks only)
# MAGIC SELECT COUNT(*) AS orders FROM workspace.de_exam_demo.orders;

# COMMAND ----------

# 1.2.2 a third file with 50 orders (Databricks only)
write_orders(101, 150)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 third run: the new file only (Databricks only)
# MAGIC COPY INTO workspace.de_exam_demo.orders
# MAGIC FROM '/Volumes/workspace/de_exam_demo/raw/orders'
# MAGIC FILEFORMAT = CSV
# MAGIC FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'true');

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.2 count: 150 (Databricks only)
# MAGIC SELECT COUNT(*) AS orders FROM workspace.de_exam_demo.orders;

# COMMAND ----------

# 1.2.5 ask a web service for JSON and check the status (Databricks only)
import requests

response = requests.get("https://pypi.org/pypi/six/1.16.0/json", timeout=30)
print(response.status_code)
files = [(f["filename"], f["packagetype"], f["size"]) for f in response.json()["urls"]]

# COMMAND ----------

# 1.2.5 target one: the raw reply, as a file in the volume (Databricks only)
spark.createDataFrame([(response.text,)], "value STRING").write.mode("overwrite").text(f"{RAW}/api")

# COMMAND ----------

# 1.2.5 target two: the rows, as a table (Databricks only)
frame = spark.createDataFrame(files, "filename STRING, packagetype STRING, size INT")
frame.write.mode("overwrite").saveAsTable("workspace.de_exam_demo.api_files")
display(spark.table("workspace.de_exam_demo.api_files").orderBy("filename"))

# COMMAND ----------

# Setup for 1.2.7: two nested orders in one JSON file
ORDERS = [
    '{"order_id": 1, "customer": {"name": "Ada", "city": "Oslo"},'
    ' "items": [{"sku": "A1", "qty": 2}, {"sku": "B2", "qty": 1}]}',
    '{"order_id": 2, "customer": {"name": "Ben", "city": "Lima"}, "items": [{"sku": "A1", "qty": 5}]}',
]
frame = spark.createDataFrame([(line,) for line in ORDERS], "value STRING").coalesce(1)
frame.write.mode("overwrite").text(f"{RAW}/nested")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.7 one row for each order, items still nested
# MAGIC SELECT order_id, customer.name, customer.city, size(items) AS items
# MAGIC FROM read_files('/Volumes/workspace/de_exam_demo/raw/nested', format => 'json')
# MAGIC ORDER BY order_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.7 one row for each item
# MAGIC SELECT order_id, customer.name, item.sku, item.qty
# MAGIC FROM read_files('/Volumes/workspace/de_exam_demo/raw/nested', format => 'json'),
# MAGIC      LATERAL explode(items) AS t(item)
# MAGIC ORDER BY order_id, item.sku;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.7 the same order in a VARIANT column (Databricks only)
# MAGIC CREATE OR REPLACE TABLE workspace.de_exam_demo.orders_variant AS
# MAGIC SELECT parse_json(value) AS raw
# MAGIC FROM read_files('/Volumes/workspace/de_exam_demo/raw/nested', format => 'text');

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.7 colon, dot and brackets (Databricks only)
# MAGIC SELECT raw:order_id::INT AS order_id, raw:customer.city::STRING AS city, raw:items[0].sku::STRING AS first_sku
# MAGIC FROM workspace.de_exam_demo.orders_variant
# MAGIC ORDER BY order_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.2.7 any file, one row each, content as bytes
# MAGIC SELECT length > 0 AS has_content
# MAGIC FROM read_files('/Volumes/workspace/de_exam_demo/raw/nested', format => 'binaryFile');
