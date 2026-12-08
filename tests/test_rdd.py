import csv
import importlib.util
import os
import sys
import tempfile
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import rdd
from rdd import format_row, parse_event, purchase_pair, revenue_pipeline, write_csv


class FakeRDD:
    def __init__(self, items):
        self.items = list(items)

    def map(self, f):
        return FakeRDD(f(x) for x in self.items)

    def filter(self, f):
        return FakeRDD(x for x in self.items if f(x))

    def reduceByKey(self, f, num_partitions=None):
        acc = {}
        for key, value in self.items:
            acc[key] = f(acc[key], value) if key in acc else value
        return FakeRDD(acc.items())

    def sortByKey(self, ascending=True, num_partitions=None):
        return FakeRDD(sorted(self.items, key=lambda kv: kv[0], reverse=not ascending))

    def collect(self):
        return list(self.items)


def event(user_id, event_type, price, n=0):
    return (
        '{"event_id": "evt-%012d", "user_id": %s, "product_id": 2000, '
        '"event_type": "%s", "price": %s, "ts": 1704067200}' % (n, user_id, event_type, price)
    )


def compute(lines):
    rows = revenue_pipeline(FakeRDD(lines)).collect()
    return [format_row(u, t) for u, t in rows]


SAMPLE = [
    '{"event_id": "evt-000000000000", "user_id": 1036, "product_id": 2003, "event_type": "add_to_cart", "price": 277.29, "ts": 1704067200}',
    '{"event_id": "evt-000000000001", "user_id": 1014, "product_id": 2004, "event_type": "purchase", "price": 126.41, "ts": 1704067260}',
    '{"event_id": "evt-000000000002", "user_id": 1006, "product_id": 2006, "event_type": "view", "price": 492.03, "ts": 1704067320}',
    '{"event_id": "evt-000000000019", "user_id": 1029, "product_id": 2000, "event_type": "purchase", "price": 401.43, "ts": 1704068340}',
    '{"event_id": "evt-000000000023", "user_id": 1049, "product_id": 2008, "event_type": "purchase", "price": 278.15, "ts": 1704068580}',
    '{"event_id": "evt-000000000029", "user_id": 1038, "product_id": 2006, "event_type": "purchase", "price": 520.12, "ts": 1704068940}',
    '{"event_id": "evt-000000000045", "user_id": 1000, "product_id": 2001, "event_type": "purchase", "price": 365.4, "ts": 1704069900}',
    '{"event_id": "evt-000000000048", "user_id": 1024, "product_id": 2004, "event_type": "purchase", "price": 124.75, "ts": 1704070080}',
    '{"event_id": "evt-000000000049", "user_id": 1018, "product_id": 2006, "event_type": "add_to_cart", "price": 501.11, "ts": 1704070140}',
]


class AmostraRealTest(unittest.TestCase):
    def test_compras_da_amostra(self):
        self.assertEqual(
            compute(SAMPLE),
            [
                [1000, "365.40"],
                [1014, "126.41"],
                [1024, "124.75"],
                [1029, "401.43"],
                [1038, "520.12"],
                [1049, "278.15"],
            ],
        )


class RegrasTest(unittest.TestCase):
    def test_soma_por_usuario_e_duas_casas(self):
        lines = [
            event(5, "purchase", "10.1", 1),
            event(5, "purchase", "0.2", 2),
            event(5, "purchase", "0.1", 3),
            event(7, "purchase", "20", 4),
        ]
        self.assertEqual(compute(lines), [[5, "10.40"], [7, "20.00"]])

    def test_soma_decimal_exata(self):
        lines = [event(1, "purchase", "0.1", n) for n in range(10)] + [event(1, "purchase", "0.2", 99)]
        self.assertEqual(compute(lines), [[1, "1.20"]])

    def test_so_usuarios_com_compra(self):
        lines = [event(1, "view", "9.99", 1), event(2, "add_to_cart", "5.00", 2), event(3, "purchase", "1.5", 3)]
        self.assertEqual(compute(lines), [[3, "1.50"]])

    def test_view_e_add_to_cart_nao_somam(self):
        lines = [event(1, "purchase", "10", 1), event(1, "view", "999", 2), event(1, "add_to_cart", "888", 3)]
        self.assertEqual(compute(lines), [[1, "10.00"]])

    def test_ordenacao_numerica_e_nao_textual(self):
        lines = [event(10, "purchase", "1", 1), event(9, "purchase", "1", 2), event(100, "purchase", "1", 3), event(2, "purchase", "1", 4)]
        self.assertEqual([r[0] for r in compute(lines)], [2, 9, 10, 100])

    def test_user_id_como_texto_ordena_numericamente(self):
        lines = [event('"10"', "purchase", "1", 1), event('"9"', "purchase", "1", 2), event(8, "purchase", "1", 3)]
        self.assertEqual([r[0] for r in compute(lines)], [8, 9, 10])

    def test_preco_como_texto_e_inteiro(self):
        lines = [event(1, "purchase", '"5.5"', 1), event(1, "purchase", "2", 2)]
        self.assertEqual(compute(lines), [[1, "7.50"]])

    def test_compra_de_valor_zero_aparece(self):
        self.assertEqual(compute([event(4, "purchase", "0", 1)]), [[4, "0.00"]])

    def test_linhas_invalidas_sao_ignoradas(self):
        lines = [
            "",
            "   ",
            "isso nao e json",
            '"event_id": "evt-1", "user_id": 1, "event_type": "purchase", "price": 5}',
            "[1, 2, 3]",
            event(1, "purchase", "null", 1),
            '{"user_id": 1, "event_type": "purchase"}',
            '{"event_type": "purchase", "price": 3}',
            event(2, "purchase", "4.25", 2),
        ]
        self.assertEqual(compute(lines), [[2, "4.25"]])

    def test_event_type_exato(self):
        lines = [event(1, "Purchase", "5", 1), event(1, "purchase ", "5", 2), event(1, "purchase", "5", 3)]
        self.assertEqual(compute(lines), [[1, "5.00"]])

    def test_sem_compras_gera_lista_vazia(self):
        self.assertEqual(compute([event(1, "view", "1", 1)]), [])
        self.assertEqual(compute([]), [])


class FuncoesTest(unittest.TestCase):
    def test_parse_event(self):
        self.assertEqual(parse_event('{"price": 1.5}'), {"price": Decimal("1.5")})
        self.assertIsNone(parse_event("lixo"))
        self.assertIsNone(parse_event("[1]"))

    def test_purchase_pair(self):
        self.assertEqual(purchase_pair({"user_id": 3, "price": Decimal("2.5")}), (3, Decimal("2.5")))
        self.assertEqual(purchase_pair({"user_id": Decimal("3.0"), "price": 2}), (3, Decimal(2)))
        self.assertIsNone(purchase_pair({"user_id": True, "price": 1}))
        self.assertIsNone(purchase_pair({"user_id": 1, "price": float("nan")}))
        self.assertIsNone(purchase_pair({"user_id": 1.5, "price": 1}))

    def test_write_csv_formato(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "revenue_by_user.csv")
            write_csv(path, [(1000, Decimal("365.4")), (1014, Decimal("126.41"))])
            with open(path, "rb") as f:
                content = f.read()
        self.assertEqual(content, b"user_id,revenue\n1000,365.40\n1014,126.41\n")

    def test_write_csv_vazio(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "o.csv")
            write_csv(path, [])
            with open(path, "rb") as f:
                self.assertEqual(f.read(), b"user_id,revenue\n")


@unittest.skipUnless(importlib.util.find_spec("pyspark"), "PySpark não instalado")
class SparkRealTest(unittest.TestCase):
    def test_run_com_spark_de_verdade(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "events.jsonl")
            out = os.path.join(tmp, "revenue_by_user.csv")
            with open(src, "w", encoding="utf-8") as f:
                f.write("\n".join(SAMPLE + [event(10, "purchase", "1.10", 90), event(9, "purchase", "2.20", 91), event(9, "purchase", "0.05", 92)]) + "\n")
            rdd.run(src, out)
            with open(out, encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["user_id", "revenue"])
        self.assertEqual(
            rows[1:],
            [["9", "2.25"], ["10", "1.10"], ["1000", "365.40"], ["1014", "126.41"], ["1024", "124.75"], ["1029", "401.43"], ["1038", "520.12"], ["1049", "278.15"]],
        )


if __name__ == "__main__":
    unittest.main()