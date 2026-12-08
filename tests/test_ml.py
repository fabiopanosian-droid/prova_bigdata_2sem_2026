import importlib.util
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

HAS_LIBS = all(importlib.util.find_spec(m) for m in ("pandas", "numpy", "sklearn"))
HAS_PARQUET = HAS_LIBS and bool(importlib.util.find_spec("pyarrow"))

if HAS_LIBS:
    import numpy as np
    import ml



def make_df(n=400, seed=0):
    import pandas as pd  
    rng = np.random.RandomState(seed)
    price = rng.uniform(5, 500, n).round(2)
    price_ratio = rng.uniform(0.2, 2.0, n).round(3)
    user_bucket = rng.randint(0, 10, n)
    converteu = ((price_ratio > 1.0) ^ (rng.rand(n) < 0.2)).astype(int)
    return pd.DataFrame(
        {
            "price": price,
            "price_ratio": price_ratio,
            "user_bucket": user_bucket,
            "event_type_idx": converteu,
            "converteu": converteu,
        }
    )


@unittest.skipUnless(HAS_LIBS, "pandas/numpy/scikit-learn não instalados")
class AcuraciaTest(unittest.TestCase):
    def test_bate_com_calculo_independente(self):
        from sklearn.model_selection import train_test_split
        from sklearn.tree import DecisionTreeClassifier

        df = make_df()
        X = df[["price", "price_ratio", "user_bucket"]].to_numpy()
        y = df["converteu"].to_numpy()
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=42, shuffle=True)
        clf = DecisionTreeClassifier(random_state=42).fit(X_tr, y_tr)
        expected = round(float((clf.predict(X_te) == y_te).mean()), 4)
        self.assertEqual(ml.compute_accuracy(df), expected)

    def test_reprodutivel(self):
        df = make_df()
        self.assertEqual(ml.compute_accuracy(df), ml.compute_accuracy(df.copy()))

    def test_arredondado_em_4_casas(self):
        acc = ml.compute_accuracy(make_df())
        self.assertEqual(acc, round(acc, 4))
        self.assertGreaterEqual(acc, 0.0)
        self.assertLessEqual(acc, 1.0)

    def test_ordem_das_colunas_do_dataframe_nao_importa(self):
        df = make_df()
        shuffled_cols = df[["converteu", "user_bucket", "event_type_idx", "price", "price_ratio"]]
        self.assertEqual(ml.compute_accuracy(df), ml.compute_accuracy(shuffled_cols))

    def test_event_type_idx_nao_e_usada(self):
        df = make_df()
        changed = df.copy()
        changed["event_type_idx"] = 1 - changed["event_type_idx"]
        self.assertEqual(ml.compute_accuracy(df), ml.compute_accuracy(changed))

    def test_ordem_das_linhas_importa(self):
        df = make_df()
        reordered = df.iloc[::-1].reset_index(drop=True)
        self.assertNotEqual(ml.compute_accuracy(df), ml.compute_accuracy(reordered))

    def test_vazamento_inflaria_a_acuracia(self):
        from sklearn.model_selection import train_test_split
        from sklearn.tree import DecisionTreeClassifier

        df = make_df()
        cols = ["price", "price_ratio", "user_bucket", "event_type_idx"]
        X_tr, X_te, y_tr, y_te = train_test_split(df[cols], df["converteu"], test_size=0.3, random_state=42, shuffle=True)
        leaked = DecisionTreeClassifier(random_state=42).fit(X_tr, y_tr).score(X_te, y_te)
        self.assertEqual(leaked, 1.0)
        self.assertLess(ml.compute_accuracy(df), 1.0)

    def test_coluna_ausente(self):
        with self.assertRaises(KeyError):
            ml.compute_accuracy(make_df().drop(columns=["user_bucket"]))


@unittest.skipUnless(HAS_LIBS, "pandas/numpy/scikit-learn não instalados")
class SaidaTest(unittest.TestCase):
    def test_json_no_formato_pedido(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "ml_metrics.json")
            ml.write_metrics(out, 0.9123)
            with open(out, encoding="utf-8") as f:
                content = f.read()
        self.assertEqual(json.loads(content), {"accuracy": 0.9123})
        self.assertEqual(list(json.loads(content)), ["accuracy"])

    def test_run_ponta_a_ponta_com_loader_simulado(self):
        df = make_df()
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "ml_metrics.json")
            with mock.patch.object(ml, "load_features", return_value=df):
                ml.run("qualquer", out)
            with open(out, encoding="utf-8") as f:
                result = json.load(f)
        self.assertEqual(result, {"accuracy": ml.compute_accuracy(df)})

    def test_resolve_input_diretorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "features.parquet")
            open(target, "w").close()
            self.assertEqual(ml.resolve_input(tmp), target)
            self.assertEqual(ml.resolve_input(target), target)


@unittest.skipUnless(HAS_PARQUET, "pyarrow não instalado")
class ParquetRealTest(unittest.TestCase):
    def test_run_lendo_parquet_de_verdade(self):
        df = make_df()
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "features.parquet")
            out = os.path.join(tmp, "ml_metrics.json")
            df.to_parquet(src, index=False)
            ml.run(src, out)
            with open(out, encoding="utf-8") as f:
                result = json.load(f)
        self.assertEqual(result, {"accuracy": ml.compute_accuracy(df)})


if __name__ == "__main__":
    unittest.main()