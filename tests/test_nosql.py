import json
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import nosql
from nosql import FIELD_ORDER, Collection, count_by_category, parse, print_catalog, run


def field_orders(products):
    return [list(p.keys()) for p in products]


def assert_roundtrip(case, text):
    first = parse(text)
    printed = print_catalog(first)
    second = parse(printed)
    case.assertEqual(second, first)
    case.assertEqual(field_orders(second), field_orders(first))
    case.assertEqual(print_catalog(second), printed)
    for order in field_orders(second):
        case.assertEqual(order, list(FIELD_ORDER))


class NormalizacaoTest(unittest.TestCase):
    def test_normaliza_tipos(self):
        products = parse(
            '[{"product_id": "007", "category": "books", "brand": "x", "price": "19.90", "title": "t"}]'
        )
        self.assertEqual(products[0]["product_id"], 7)
        self.assertIsInstance(products[0]["product_id"], int)
        self.assertEqual(products[0]["price"], 19.9)
        self.assertIsInstance(products[0]["price"], float)

    def test_product_id_float_inteiro_e_preco_inteiro(self):
        products = parse('[{"product_id": 12.0, "category": "a", "brand": "b", "price": 10, "title": "t"}]')
        self.assertEqual(products[0]["product_id"], 12)
        self.assertIsInstance(products[0]["product_id"], int)
        self.assertIsInstance(products[0]["price"], float)

    def test_ordem_dos_campos(self):
        text = '[{"title": "t", "price": 1, "brand": "b", "category": "c", "product_id": 1}]'
        self.assertEqual(field_orders(parse(text)), [list(FIELD_ORDER)])

    def test_rejeita_entrada_invalida(self):
        with self.assertRaises(ValueError):
            parse('{"product_id": 1}')
        with self.assertRaises(ValueError):
            parse('[{"category": "a"}]')
        with self.assertRaises(ValueError):
            parse('[{"product_id": "abc"}]')
        with self.assertRaises(ValueError):
            parse('[{"product_id": 1.5}]')
        with self.assertRaises(ValueError):
            parse('[{"product_id": 1, "price": "NaN"}]')


class RoundTripTest(unittest.TestCase):
    def test_catalogo_simples(self):
        assert_roundtrip(
            self,
            '[{"product_id": "2", "category": "a", "brand": "b", "price": "3.5", "title": "t"},'
            ' {"title": "u", "price": 4, "brand": "c", "category": "d", "product_id": 1.0}]',
        )

    def test_catalogo_vazio(self):
        assert_roundtrip(self, "[]")
        self.assertEqual(parse("[]"), [])

    def test_unicode_aspas_e_escapes(self):
        title = 'Café "extra" \\ forte\nnova linha 日本語 😀'
        text = json.dumps(
            [{"product_id": 1, "category": "Bebidas", "brand": "Açaí", "price": 9.99, "title": title}]
        )
        assert_roundtrip(self, text)
        self.assertEqual(parse(print_catalog(parse(text)))[0]["title"], title)

    def test_campos_ausentes_e_nulos(self):
        assert_roundtrip(self, '[{"product_id": 1}, {"product_id": 2, "price": null, "category": null}]')

    def test_precos_extremos(self):
        assert_roundtrip(
            self,
            '[{"product_id": 1, "price": 0.1}, {"product_id": 2, "price": 1e22},'
            ' {"product_id": 3, "price": 123456789.123456789}, {"product_id": 4, "price": -0.0}]',
        )

    def test_printer_emite_campos_na_ordem_canonica(self):
        products = parse('[{"title": "t", "price": 1, "brand": "b", "category": "c", "product_id": 1}]')
        printed = json.loads(print_catalog(products), object_pairs_hook=lambda pairs: [k for k, _ in pairs])
        self.assertEqual(printed, [list(FIELD_ORDER)])

    def test_propriedade_com_catalogos_aleatorios(self):
        rng = random.Random(42)
        pool = list('abcXYZ áéç日本😀"\\\n\t')
        for _ in range(200):
            raw = []
            for i in range(rng.randint(0, 8)):
                pid = rng.choice([i, str(i), f"{i:03d}", float(i)])
                price = rng.choice([rng.randint(0, 999), round(rng.uniform(0, 999), 2), f"{rng.uniform(0, 99):.2f}", None])
                item = {
                    "product_id": pid,
                    "category": rng.choice(["a", "b", "Ç", None]),
                    "brand": "".join(rng.choice(pool) for _ in range(rng.randint(0, 6))),
                    "price": price,
                    "title": "".join(rng.choice(pool) for _ in range(rng.randint(0, 12))),
                }
                keys = list(item)
                rng.shuffle(keys)
                raw.append({k: item[k] for k in keys})
            assert_roundtrip(self, json.dumps(raw))


class AgregacaoTest(unittest.TestCase):
    def products(self):
        return parse(
            json.dumps(
                [
                    {"product_id": 1, "category": "toys", "brand": "a", "price": 1, "title": "x"},
                    {"product_id": 2, "category": "books", "brand": "a", "price": 2, "title": "y"},
                    {"product_id": 3, "category": "toys", "brand": "b", "price": 3, "title": "z"},
                    {"product_id": 4, "category": "Books", "brand": "b", "price": 4, "title": "w"},
                    {"product_id": 5, "category": None, "brand": "b", "price": 5, "title": "v"},
                ]
            )
        )

    def test_contagem_por_categoria(self):
        self.assertEqual(count_by_category(self.products()), {"Books": 1, "books": 1, "toys": 2})

    def test_chaves_ordenadas(self):
        self.assertEqual(list(count_by_category(self.products())), ["Books", "books", "toys"])

    def test_catalogo_vazio(self):
        self.assertEqual(count_by_category([]), {})

    def test_pipeline_generico(self):
        catalog = Collection(self.products())
        rows = catalog.aggregate(
            [
                {"$group": {"_id": "$brand", "total": {"$sum": "$price"}}},
                {"$sort": {"total": -1}},
            ]
        )
        self.assertEqual(rows, [{"_id": "b", "total": 12.0}, {"_id": "a", "total": 3.0}])

    def test_estagio_desconhecido(self):
        with self.assertRaises(ValueError):
            Collection([]).aggregate([{"$lookup": {}}])


class EstagioTest(unittest.TestCase):
    def test_run_ponta_a_ponta(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "products.json")
            out = os.path.join(tmp, "catalog_query.json")
            with open(src, "w", encoding="utf-8") as f:
                json.dump(
                    [
                        {"product_id": "2", "category": "zebra", "brand": "b", "price": "1.5", "title": "t"},
                        {"product_id": 1, "category": "açaí", "brand": "b", "price": 2, "title": "u"},
                        {"product_id": 3, "category": "zebra", "brand": "c", "price": 3, "title": "v"},
                    ],
                    f,
                )
            run(src, out)
            with open(out, encoding="utf-8") as f:
                content = f.read()
            self.assertEqual(json.loads(content), {"zebra": 2, "açaí": 1})
            self.assertEqual(list(json.loads(content)), sorted(["zebra", "açaí"]))
            self.assertIn("açaí", content)

    def test_run_aceita_diretorio_de_entrada(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "products.json"), "w", encoding="utf-8") as f:
                f.write('[{"product_id": 1, "category": "a"}]')
            out = os.path.join(tmp, "out.json")
            run(tmp, out)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"a": 1})


if __name__ == "__main__":
    unittest.main()
