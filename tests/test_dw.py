import os
import sys
import tempfile
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from dw import read_revenues, run, top_categories, write_csv


def D(*pairs):
    return [(c, Decimal(v)) for c, v in pairs]


def write_input(tmp, text, name="revenue_by_category.csv"):
    path = os.path.join(tmp, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


class TopCategoriasTest(unittest.TestCase):
    def test_ordena_por_receita_decrescente_e_numera_rank(self):
        result = top_categories(D(("a", "10"), ("b", "30"), ("c", "20")))
        self.assertEqual(result, [("b", Decimal("30"), 1), ("c", Decimal("20"), 2), ("a", Decimal("10"), 3)])

    def test_fica_so_com_5(self):
        rows = D(*[(f"c{i}", str(i)) for i in range(1, 9)])
        result = top_categories(rows)
        self.assertEqual([r[0] for r in result], ["c8", "c7", "c6", "c5", "c4"])
        self.assertEqual([r[2] for r in result], [1, 2, 3, 4, 5])

    def test_menos_de_5_devolve_todas(self):
        self.assertEqual(len(top_categories(D(("a", "1"), ("b", "2")))), 2)
        self.assertEqual(top_categories([]), [])

    def test_empate_desempata_por_categoria_crescente(self):
        result = top_categories(D(("zebra", "10.00"), ("abelha", "10.00"), ("Maca", "10.00")))
        self.assertEqual([r[0] for r in result], ["Maca", "abelha", "zebra"])
        self.assertEqual([r[2] for r in result], [1, 2, 3])

    def test_empate_na_fronteira_do_quinto_lugar(self):
        rows = D(("a", "50"), ("b", "40"), ("c", "30"), ("d", "20"), ("z", "10"), ("m", "10"))
        self.assertEqual([r[0] for r in top_categories(rows)], ["a", "b", "c", "d", "m"])

    def test_compara_numericamente_e_nao_como_texto(self):
        result = top_categories(D(("a", "9.00"), ("b", "10.00"), ("c", "100.50")))
        self.assertEqual([r[0] for r in result], ["c", "b", "a"])

    def test_valores_iguais_com_escrita_diferente_empatam(self):
        result = top_categories(D(("b", "5"), ("a", "5.00"), ("c", "5.0")))
        self.assertEqual([r[0] for r in result], ["a", "b", "c"])


class LeituraTest(unittest.TestCase):
    def test_le_csv_do_estagio_sql(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_input(tmp, "category,revenue\nBooks,1.00\ntoys,10.30\n")
            self.assertEqual(read_revenues(path), D(("Books", "1.00"), ("toys", "10.30")))

    def test_bom_e_linhas_invalidas(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_input(tmp, "\ufeffcategory,revenue\nBooks,1.00\nlixo,abc\nnan,NaN\ntoys,2.00\n")
            self.assertEqual(read_revenues(path), D(("Books", "1.00"), ("toys", "2.00")))

    def test_coluna_ausente_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_input(tmp, "categoria,receita\na,1\n")
            with self.assertRaises(KeyError):
                read_revenues(path)

    def test_arquivo_totalmente_vazio(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(read_revenues(write_input(tmp, "")), [])


class SaidaTest(unittest.TestCase):
    def test_csv_byte_a_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "top_categories.csv")
            write_csv(out, [("a,b", Decimal("3.5"), 1), ("toys", Decimal("1"), 2)])
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b'category,revenue,rank\n"a,b",3.50,1\ntoys,1.00,2\n')

    def test_ponta_a_ponta(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = write_input(
                tmp,
                "category,revenue\nBooks,1.00\nbooks,12.50\ntoys,10.30\nA,12.50\nB,0.10\nC,99.99\nD,5\n",
            )
            out = os.path.join(tmp, "top_categories.csv")
            run(src, out)
            with open(out, "rb") as f:
                self.assertEqual(
                    f.read(),
                    b"category,revenue,rank\nC,99.99,1\nA,12.50,2\nbooks,12.50,3\ntoys,10.30,4\nD,5.00,5\n",
                )

    def test_entrada_em_diretorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_input(tmp, "category,revenue\nx,2.00\n")
            out = os.path.join(tmp, "top_categories.csv")
            run(tmp, out)
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b"category,revenue,rank\nx,2.00,1\n")

    def test_entrada_so_com_cabecalho(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = write_input(tmp, "category,revenue\n")
            out = os.path.join(tmp, "top_categories.csv")
            run(src, out)
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b"category,revenue,rank\n")

    def test_entrada_inexistente_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                run(os.path.join(tmp, "nao_existe.csv"), os.path.join(tmp, "o.csv"))


if __name__ == "__main__":
    unittest.main()