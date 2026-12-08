import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import nlp
from nlp import NEGATIVE, POSITIVE, analyze, classify, read_reviews, run, sort_rows, write_csv


def review(review_id, text):
    return {"review_id": review_id, "text": text}


class LexicoTest(unittest.TestCase):
    def test_tamanho_dos_lexicos(self):
        self.assertEqual(len(POSITIVE), 14)
        self.assertEqual(len(NEGATIVE), 9)
        self.assertFalse(POSITIVE & NEGATIVE)

    def test_pos_neg_neu(self):
        self.assertEqual(classify("adorei o produto".split()), "pos")
        self.assertEqual(classify("pessimo produto".split()), "neg")
        self.assertEqual(classify("produto chegou hoje".split()), "neu")

    def test_empate_e_zero_a_zero_sao_neutros(self):
        self.assertEqual(classify("adorei mas pessimo".split()), "neu")
        self.assertEqual(classify([]), "neu")

    def test_conta_ocorrencias_e_nao_palavras_distintas(self):
        self.assertEqual(classify("muito muito ruim".split()), "pos")
        self.assertEqual(classify("ruim ruim ruim bem bem".split()), "neg")

    def test_nao_e_bem_seguem_o_contrato(self):
        self.assertEqual(classify("nao funcionou bem".split()), "pos")
        self.assertEqual(classify("nao gostei".split()), "neu")

    def test_comparacao_exata_sem_normalizar(self):
        self.assertEqual(classify("Adorei".split()), "neu")
        self.assertEqual(classify("adorei!".split()), "neu")
        self.assertEqual(classify("ÓTIMA otima".split()), "pos")


class TokensTest(unittest.TestCase):
    def test_conta_por_espaco_em_branco(self):
        self.assertEqual(analyze(review(1, "a b  c\td\ne"))[1], 5)
        self.assertEqual(analyze(review(1, "  a  "))[1], 1)

    def test_vazio_ausente_e_nulo(self):
        self.assertEqual(analyze(review(1, "")), (1, 0, "neu"))
        self.assertEqual(analyze(review(1, "   ")), (1, 0, "neu"))
        self.assertEqual(analyze(review(1, None)), (1, 0, "neu"))
        self.assertEqual(analyze({"review_id": 1}), (1, 0, "neu"))

    def test_pontuacao_conta_como_parte_do_token(self):
        self.assertEqual(analyze(review(1, "muito bom, adorei!"))[1], 3)


class OrdenacaoTest(unittest.TestCase):
    def test_ids_inteiros_ordenam_numericamente(self):
        rows = [(10, 1, "neu"), (2, 1, "neu"), (9, 1, "neu")]
        self.assertEqual([r[0] for r in sort_rows(rows)], [2, 9, 10])

    def test_ids_numericos_em_texto_ordenam_numericamente(self):
        rows = [("10", 1, "neu"), ("9", 1, "neu"), ("100", 1, "neu")]
        self.assertEqual([r[0] for r in sort_rows(rows)], ["9", "10", "100"])

    def test_ids_alfanumericos_ordenam_como_texto(self):
        rows = [("r-010", 1, "neu"), ("r-002", 1, "neu"), ("a-1", 1, "neu")]
        self.assertEqual([r[0] for r in sort_rows(rows)], ["a-1", "r-002", "r-010"])

    def test_ids_repetidos_mantem_ordem_original(self):
        rows = [(1, 3, "pos"), (1, 5, "neg"), (0, 1, "neu")]
        self.assertEqual(sort_rows(rows), [(0, 1, "neu"), (1, 3, "pos"), (1, 5, "neg")])


class LeituraTest(unittest.TestCase):
    def test_linhas_invalidas_sao_ignoradas(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "reviews.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps(review(1, "adorei")) + "\n")
                f.write("\n")
                f.write("lixo\n")
                f.write("[1, 2]\n")
                f.write('{"text": "sem id"}\n')
                f.write(json.dumps(review(2, "pessimo")))
            self.assertEqual(read_reviews(path), [(1, 1, "pos"), (2, 1, "neg")])


class SaidaTest(unittest.TestCase):
    def test_csv_byte_a_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sentiment.csv")
            write_csv(path, [(1, 3, "pos"), ("a,b", 0, "neu")])
            with open(path, "rb") as f:
                self.assertEqual(f.read(), b'review_id,tokens,sentiment\n1,3,pos\n"a,b",0,neu\n')

    def test_ponta_a_ponta(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "reviews.jsonl")
            out = os.path.join(tmp, "sentiment.csv")
            with open(src, "w", encoding="utf-8") as f:
                for item in [
                    review(10, "excelente produto adorei"),
                    review(2, "chegou quebrou pessimo"),
                    review(9, "produto normal"),
                    review(1, "nao funcionou bem"),
                ]:
                    f.write(json.dumps(item) + "\n")
            run(src, out)
            with open(out, "rb") as f:
                self.assertEqual(
                    f.read(),
                    b"review_id,tokens,sentiment\n1,3,pos\n2,3,neg\n9,2,neu\n10,3,pos\n",
                )

    def test_entrada_em_diretorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "reviews.jsonl"), "w", encoding="utf-8") as f:
                f.write(json.dumps(review(1, "ruim")) + "\n")
            out = os.path.join(tmp, "sentiment.csv")
            run(tmp, out)
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b"review_id,tokens,sentiment\n1,1,neg\n")

    def test_arquivo_vazio_gera_so_cabecalho(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "reviews.jsonl")
            open(src, "w").close()
            out = os.path.join(tmp, "sentiment.csv")
            run(src, out)
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b"review_id,tokens,sentiment\n")

    def test_entrada_inexistente_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                run(os.path.join(tmp, "nao_existe.jsonl"), os.path.join(tmp, "o.csv"))


if __name__ == "__main__":
    unittest.main()