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

# COMMAND ----------

# Setup for 2.3.1: a bronze table where every column is text
bronze = [
    ("1", "10.50", "2026-01-05 09:00:00"),
    ("2", None, "2026-01-05 10:30:00"),
    (None, "7.00", "2026-01-06 08:15:00"),
    ("4", "abc", "2026-01-06 11:45:00"),
]
frame = spark.createDataFrame(bronze, "order_id STRING, amount STRING, ordered_at STRING")
frame.write.mode("overwrite").saveAsTable("workspace.de_exam_demo.bronze_orders")

# COMMAND ----------

# 2.3.1 read bronze, as it is
display(spark.table("workspace.de_exam_demo.bronze_orders").orderBy("ordered_at"))

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.1 drop rows without an id, cast the text, fill what is missing with 0
# MAGIC CREATE OR REPLACE TEMP VIEW clean_orders AS
# MAGIC SELECT CAST(order_id AS INT) AS order_id,
# MAGIC        COALESCE(TRY_CAST(amount AS DOUBLE), 0) AS amount,
# MAGIC        CAST(ordered_at AS TIMESTAMP) AS ordered_at
# MAGIC FROM workspace.de_exam_demo.bronze_orders
# MAGIC WHERE order_id IS NOT NULL;

# COMMAND ----------

# 2.3.1 write silver and look at it
spark.table("clean_orders").write.mode("overwrite").saveAsTable("workspace.de_exam_demo.silver_orders")
display(spark.table("workspace.de_exam_demo.silver_orders").orderBy("order_id"))

# COMMAND ----------

# 2.3.1 verify: rows, rows without an id, types
silver = spark.table("workspace.de_exam_demo.silver_orders")
print("rows", silver.count())
print("rows without an id", silver.where("order_id IS NULL").count())
print(silver.dtypes)

# COMMAND ----------

# Setup for 2.3.3: raw orders with packed names and a list of tags
from pyspark.sql import functions as F

raw_orders = spark.createDataFrame(
    [
        (1, "Ada Berg", 2, 5.0, "paid", ["new", "gift", "eu"]),
        (2, "Ben Costa", 1, 8.0, "open", ["eu"]),
        (3, "Cleo Diaz", 0, 9.0, "paid", None),
    ],
    "cust_id INT, full_name STRING, quantity INT, price DOUBLE, status STRING, tags ARRAY<STRING>",
)

# COMMAND ----------

# 2.3.3 add a column, rename one, split one, drop two
orders = (
    raw_orders.withColumn("total", F.col("price") * F.col("quantity"))
    .withColumnRenamed("cust_id", "customer_id")
    .withColumn("first_name", F.split("full_name", " ")[0])
    .withColumn("last_name", F.split("full_name", " ")[1])
    .drop("full_name", "price")
)
display(orders.orderBy("customer_id"))

# COMMAND ----------

# 2.3.3 one row for each tag: the order without tags is gone
display(orders.select("customer_id", F.explode("tags").alias("tag")).orderBy("customer_id", "tag"))

# COMMAND ----------

# 2.3.3 explode_outer keeps it, with a null
display(orders.select("customer_id", F.explode_outer("tags").alias("tag")).orderBy("customer_id", "tag"))

# COMMAND ----------

# 2.3.3 filter with two conditions, then fix the column order
paid = orders.filter((F.col("total") > 0) & (F.col("status") == "paid"))
final = paid.select("customer_id", "first_name", "last_name", "total")
display(final)
print(final.dtypes)

# COMMAND ----------

# Setup for 2.3.4: 880 orders, then 120 of them again with a later status
from pyspark.sql import functions as F

first = spark.range(1, 881).selectExpr("CAST(id AS INT) AS order_id", "'open' AS status", "1 AS updated_at")
again = spark.range(1, 121).selectExpr("CAST(id AS INT) AS order_id", "'paid' AS status", "2 AS updated_at")
events = first.unionAll(again)

# COMMAND ----------

# 2.3.4 1,000 rows, 120 repeated
print("rows", events.count())
print("different orders", events.select("order_id").distinct().count())

# COMMAND ----------

# 2.3.4 dropDuplicates: one row for each order, but which one is not promised
print("rows", events.dropDuplicates(["order_id"]).count())

# COMMAND ----------

# 2.3.4 row_number: the latest row wins, every time
from pyspark.sql import Window

latest = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc())
clean = events.withColumn("n", F.row_number().over(latest)).where("n = 1").drop("n")
print("rows", clean.count())
display(clean.groupBy("status").count().orderBy("status"))

# COMMAND ----------

# Setup for 2.3.5: 10,000 sales of 5,000 customers; every tenth amount is missing
from pyspark.sql import functions as F

sales = spark.range(1, 10001).selectExpr(
    "IF(id % 2 = 0, 'north', 'south') AS region",
    "id % 5000 AS customer",
    "IF(id % 10 = 0, NULL, CAST(id % 7 AS DOUBLE)) AS amount",
)

# COMMAND ----------

# 2.3.5 count(*) counts rows, count(amount) skips nulls
display(
    sales.groupBy("region")
    .agg(
        F.count("*").alias("sales"),
        F.count("amount").alias("with_amount"),
        F.round(F.mean("amount"), 4).alias("mean"),
    )
    .orderBy("region")
)

# COMMAND ----------

# 2.3.5 mean and avg are the same, and both skip nulls
display(sales.agg(F.round(F.mean("amount"), 4).alias("mean"), F.round(F.avg("amount"), 4).alias("avg")))

# COMMAND ----------

# 2.3.5 exact and approximate number of customers
exact = sales.select("customer").distinct().count()
near = sales.agg(F.approx_count_distinct("customer")).first()[0]
print("exact", exact)
print("approximate is within 15 percent:", abs(near - exact) / exact < 0.15)

# COMMAND ----------

# 2.3.5 the shape of a table in one call
display(sales.select("amount").summary())

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.8 a table with an id and a price (Databricks only)
# MAGIC CREATE OR REPLACE TABLE workspace.de_exam_demo.prices AS
# MAGIC SELECT 1 AS product_id, CAST(9.5 AS DECIMAL(10, 2)) AS price;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.8 two rules; the rows already there are checked first (Databricks only)
# MAGIC ALTER TABLE workspace.de_exam_demo.prices ALTER COLUMN product_id SET NOT NULL;
# MAGIC ALTER TABLE workspace.de_exam_demo.prices ADD CONSTRAINT positive_price CHECK (price > 0);

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.8 a good row goes in (Databricks only)
# MAGIC INSERT INTO workspace.de_exam_demo.prices VALUES (2, 4.0);

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.8 a negative price: THIS CELL MUST FAIL (Databricks only)
# MAGIC INSERT INTO workspace.de_exam_demo.prices VALUES (3, -1.0);

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.8 still two rows (Databricks only)
# MAGIC SELECT * FROM workspace.de_exam_demo.prices ORDER BY product_id;

# COMMAND ----------

# Setup for the job lessons 3.4.1, 3.4.4, 3.4.5, 4.6.1 and 4.6.2: a folder and a table to watch (Databricks only)
spark.createDataFrame([("start",)], "value STRING").write.mode("overwrite").text(f"{RAW}/incoming")
spark.sql("CREATE OR REPLACE TABLE workspace.de_exam_demo.watched (id INT)")

# COMMAND ----------

# 3.4.4 a new file lands in the watched folder (Databricks only)
spark.createDataFrame([("new file",)], "value STRING").write.mode("append").text(f"{RAW}/incoming")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.4.5 a new row in the watched table (Databricks only)
# MAGIC INSERT INTO workspace.de_exam_demo.watched VALUES (1);

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.2 a table to share (Databricks only)
# MAGIC CREATE OR REPLACE TABLE workspace.de_exam_demo.team_orders AS
# MAGIC SELECT 1 AS order_id, 'north' AS region, 'ada@example.com' AS email
# MAGIC UNION ALL SELECT 2, 'south', 'ben@example.com';

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.2 give one privilege to one group (Databricks only)
# MAGIC GRANT SELECT ON TABLE workspace.de_exam_demo.team_orders TO `account users`;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.2 the group is in the list (Databricks only)
# MAGIC SHOW GRANTS ON TABLE workspace.de_exam_demo.team_orders;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.2 take it back (Databricks only)
# MAGIC REVOKE SELECT ON TABLE workspace.de_exam_demo.team_orders FROM `account users`;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.2 the group is gone from the list (Databricks only)
# MAGIC SHOW GRANTS ON TABLE workspace.de_exam_demo.team_orders;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.3 before: two rows, both addresses (Databricks only)
# MAGIC SELECT * FROM workspace.de_exam_demo.team_orders ORDER BY order_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.3 two rules for people outside the group demo_admins (Databricks only)
# MAGIC CREATE OR REPLACE FUNCTION workspace.de_exam_demo.north_only(region STRING)
# MAGIC RETURN is_account_group_member('demo_admins') OR region = 'north';
# MAGIC CREATE OR REPLACE FUNCTION workspace.de_exam_demo.hide_email(email STRING)
# MAGIC RETURN CASE WHEN is_account_group_member('demo_admins') THEN email ELSE '***' END;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.3 attach them to the table (Databricks only)
# MAGIC ALTER TABLE workspace.de_exam_demo.team_orders SET ROW FILTER workspace.de_exam_demo.north_only ON (region);
# MAGIC ALTER TABLE workspace.de_exam_demo.team_orders ALTER COLUMN email SET MASK workspace.de_exam_demo.hide_email;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.3 after: one row, address hidden (Databricks only)
# MAGIC SELECT * FROM workspace.de_exam_demo.team_orders ORDER BY order_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 4.7.3 take both off again (Databricks only)
# MAGIC ALTER TABLE workspace.de_exam_demo.team_orders DROP ROW FILTER;
# MAGIC ALTER TABLE workspace.de_exam_demo.team_orders ALTER COLUMN email DROP MASK;
