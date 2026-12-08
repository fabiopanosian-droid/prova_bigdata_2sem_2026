import csv
import importlib.util
import os
import sqlite3
import sys
import tempfile
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import sql
from sql import build_query, format_row, write_csv

PRODUCTS = [
    (2000, "toys"),
    (2001, "books"),
    (2002, "books"),
    (2003, None),
    (2004, "Books"),
]

EVENTS = [
    (2000, "purchase", 10.10),
    (2000, "purchase", 0.20),
    (2000, "view", 999.0),
    (2001, "purchase", 5.0),
    (2001, "add_to_cart", 888.0),
    (2002, "purchase", 7.5),
    (2003, "purchase", 50.0),
    (2999, "purchase", 70.0),
    (2004, "purchase", 1.0),
]


def run_sqlite(events, products):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE events (product_id INTEGER, event_type TEXT, price REAL)")
    conn.execute("CREATE TABLE products (product_id INTEGER, category TEXT)")
    conn.executemany("INSERT INTO events VALUES (?, ?, ?)", events)
    conn.executemany("INSERT INTO products VALUES (?, ?)", products)
    rows = conn.execute(build_query("REAL")).fetchall()
    conn.close()
    return [format_row(c, r) for c, r in rows]


class LogicaDaConsultaTest(unittest.TestCase):
    def test_receita_por_categoria(self):
        self.assertEqual(
            run_sqlite(EVENTS, PRODUCTS),
            [["Books", "1.00"], ["books", "12.50"], ["toys", "10.30"]],
        )

    def test_so_purchase_conta(self):
        events = [(2000, "view", 5.0), (2000, "add_to_cart", 6.0)]
        self.assertEqual(run_sqlite(events, PRODUCTS), [])

    def test_compra_sem_produto_e_categoria_nula_ficam_fora(self):
        events = [(2999, "purchase", 70.0), (2003, "purchase", 50.0)]
        self.assertEqual(run_sqlite(events, PRODUCTS), [])

    def test_ordenacao_por_categoria(self):
        products = [(1, "zebra"), (2, "abelha"), (3, "Maca")]
        events = [(1, "purchase", 1.0), (2, "purchase", 2.0), (3, "purchase", 3.0)]
        self.assertEqual([r[0] for r in run_sqlite(events, products)], ["Maca", "abelha", "zebra"])

    def test_duas_casas_decimais(self):
        events = [(2000, "purchase", 1.0), (2000, "purchase", 2.5)]
        self.assertEqual(run_sqlite(events, PRODUCTS), [["toys", "3.50"]])

    def test_sem_dados(self):
        self.assertEqual(run_sqlite([], PRODUCTS), [])

    def test_consulta_usa_decimal_no_spark(self):
        self.assertIn("DECIMAL(38,10)", build_query())
        self.assertIn("e.event_type = 'purchase'", build_query())


class SaidaTest(unittest.TestCase):
    def test_format_row_com_decimal(self):
        self.assertEqual(format_row("a", Decimal("3.5")), ["a", "3.50"])
        self.assertEqual(format_row("a", Decimal("1234.00")), ["a", "1234.00"])

    def test_csv_byte_a_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "revenue_by_category.csv")
            write_csv(path, [("Books", Decimal("1")), ("toys", Decimal("10.3"))])
            with open(path, "rb") as f:
                self.assertEqual(f.read(), b"category,revenue\nBooks,1.00\ntoys,10.30\n")

    def test_csv_vazio(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "o.csv")
            write_csv(path, [])
            with open(path, "rb") as f:
                self.assertEqual(f.read(), b"category,revenue\n")

    def test_entrada_sem_parquet_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                sql.run(tmp, os.path.join(tmp, "o.csv"))


@unittest.skipUnless(importlib.util.find_spec("pyspark"), "PySpark não instalado")
class SparkRealTest(unittest.TestCase):
    def test_run_com_spark_de_verdade(self):
        from pyspark.sql import SparkSession

        with tempfile.TemporaryDirectory() as tmp:
            spark = SparkSession.builder.master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
            try:
                events = spark.createDataFrame(EVENTS, ["product_id", "event_type", "price"])
                products = spark.createDataFrame(PRODUCTS, "product_id long, category string")
                events.write.parquet(os.path.join(tmp, "events.parquet"))
                products.write.parquet(os.path.join(tmp, "products.parquet"))
            finally:
                spark.stop()
            out = os.path.join(tmp, "revenue_by_category.csv")
            sql.run(tmp, out)
            with open(out, encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
        self.assertEqual(
            rows,
            [["category", "revenue"], ["Books", "1.00"], ["books", "12.50"], ["toys", "10.30"]],
        )


if __name__ == "__main__":
    unittest.main()