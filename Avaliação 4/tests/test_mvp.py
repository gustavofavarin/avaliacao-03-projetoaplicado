"""
tests/test_mvp.py - Plano de testes automatizado do MVP (AV 04).
Rodar na raiz do projeto:  python -m unittest discover -s tests -v
"""
import importlib
import os
import sys
import tempfile
import unittest
from decimal import Decimal

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
app = importlib.import_module("07_gerador_certificado")
EX = os.path.join(RAIZ, "exemplos")
P1208 = os.path.join(EX, "importacao_703.1208.xlsx")
P1305 = os.path.join(EX, "importacao_703.1305.xlsx")
P1410 = os.path.join(EX, "importacao_703.1410_com_erros.xlsx")
S = app.Saneador


def param(m1, m2, nominal="10", tsup="0.1", tinf="-0.1", u="0.002"):
    return app.MedicaoParametro("P01", "Teste", Decimal(nominal), Decimal(tsup), Decimal(tinf),
                                [Decimal(m1), Decimal(m2)], Decimal(u), Decimal(2))


class TestHigienizacao(unittest.TestCase):
    def test_ct01_nulos(self):                       # ETL12
        for v in (None, "", "   ", "-", "---", "null"):
            self.assertTrue(S.eh_nulo(v), v)
        self.assertFalse(S.eh_nulo(0))               # RN09: zero nao e nulo

    def test_ct02_decimal_virgula_e_texto(self):     # ETL29 / ETL30
        self.assertEqual(S.decimal("12,1052104"), Decimal("12.1052104"))
        self.assertEqual(S.decimal("0"), Decimal("0"))
        with self.assertRaises(ValueError):
            S.decimal("abc")

    def test_ct03_texto_e_acento_corrompido(self):   # ETL10 / ETL11 / ETL16
        self.assertEqual(S.texto("DiÃ¢metro 1"), "Diâmetro 1")
        self.assertEqual(S.texto("  Dispositivo   de controle "), "Dispositivo de controle")
        self.assertEqual(S.nome_proprio("  CARLOS SILVA "), "Carlos Silva")

    def test_ct04_codigo_preserva_pontos_e_zeros(self):   # ETL14 / ETL57
        self.assertEqual(S.codigo(" 703.1208 "), "703.1208")
        self.assertEqual(S.codigo("t001"), "T001")

    def test_ct05_datas(self):                       # ETL21 / ETL23 / ETL27
        self.assertEqual(S.data("26/08/2026"), "2026-08-26")
        for ruim in ("00/00/0000", "31/02/2026", "01/01/2999"):
            with self.assertRaises(ValueError):
                S.data(ruim)

    def test_ct06_cabecalhos_portugues_ingles(self):  # ETL06 / ETL19
        for cab, esperado in (("DIMENSION", "parametro"), ("Characteristic", "parametro"),
                              ("+TOL", "tol_superior"), ("-TOL", "tol_inferior"),
                              ("Upper Tol", "tol_superior"), ("MEAS 2", "medicao_2"), ("Meas1", "medicao_1")):
            self.assertEqual(S.COLUNAS.get(S.chave(cab)), esperado, cab)


class TestRegraMetrologica(unittest.TestCase):
    def test_ct07_media_desvio_erro(self):           # RN23 / RN24 / RN25
        p = param("10.0412", "10.0436")
        self.assertEqual(p.media, Decimal("10.0424"))
        self.assertEqual(p.erro, Decimal("0.0424"))
        self.assertAlmostEqual(float(p.desvio_padrao), 0.0016970563, places=9)

    def test_ct08_conforme(self):                    # RN31 / RN32
        self.assertEqual(param("10.0412", "10.0436").situacao, "CONFORME")

    def test_ct09_nao_conforme(self):                # RN34
        self.assertEqual(param("10.1052", "10.1068").situacao, "NAO_CONFORME")

    def test_ct10_inconclusivo(self):                # RN33: media dentro, media + U fora
        self.assertEqual(param("10.0987", "10.0995").situacao, "INCONCLUSIVO")

    def test_ct11_limite_inferior_com_sinal(self):   # A08 / RN30: erro da planilha legada corrigido
        p = param("9.9890", "9.9904", tsup="0.1", tinf="-0.05")
        self.assertEqual(p.limite_inferior, Decimal("9.95"))
        self.assertEqual(p.situacao, "CONFORME")

    def test_ct12_limite_exato_sem_erro_de_float(self):   # ETL32: media - U == LI
        p = param("9.9815", "9.9825", tsup="0.02", tinf="-0.02")
        self.assertEqual(p.media - p.incerteza, p.limite_inferior)
        self.assertEqual(p.situacao, "CONFORME")

    def test_ct13_tolerancias_invalidas(self):       # ETL46 / RN26
        with self.assertRaises(ValueError):
            param("10", "10", tsup="-0.1", tinf="0")
        with self.assertRaises(ValueError):
            param("10", "10", u="-0.002")


class TestFluxoIntegrado(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.PASTA_LOGS = os.path.join(self.tmp.name, "logs")
        app.PASTA_CERT = os.path.join(self.tmp.name, "certificados")
        self.banco = app.abrir_banco(os.path.join(self.tmp.name, "teste.db"))

    def tearDown(self):
        self.banco.fechar()
        self.tmp.cleanup()

    def contar(self, tabela):
        return self.banco.conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]

    def test_ct14_importa_14_parametros_2_repeticoes(self):   # RF01-B
        cal, _ = app.importar_planilha(self.banco, P1208)
        self.assertTrue(cal.valida)
        self.assertEqual(len(cal.parametros), 14)
        self.assertEqual(self.contar("medicoes"), 14)
        self.assertEqual(cal.meta["tecnico"], "Carlos Silva")
        self.assertEqual(cal.meta["matricula"], "T001")
        self.assertEqual(len(cal.avisos), 1)                 # -TOL positivo convertido

    def test_ct15_planilha_com_erros_nao_grava_nada(self):  # ETL60 / ETL63
        cal, _ = app.importar_planilha(self.banco, P1410)
        self.assertFalse(cal.valida)
        self.assertEqual(len(cal.erros), 4)
        self.assertEqual(self.contar("medicoes"), 0)
        self.assertEqual(self.contar("equipamentos"), 0)

    def test_ct16_coluna_obrigatoria_ausente(self):        # ETL07 / RN06
        from openpyxl import Workbook
        arq = os.path.join(self.tmp.name, "sem_meas2.xlsx")
        wb = Workbook()
        wb.active.append(["DIMENSION", "NOMINAL", "+TOL", "-TOL", "MEAS 1"])
        wb.active.append(["Diâmetro", 10, 0.1, 0, 10.01])
        wb.save(arq)
        cal = app.ler_calibracao(arq)
        self.assertIn("MEAS 2", cal.erros[0][1])

    def test_ct17_reimportacao_nao_duplica(self):          # ETL61
        app.importar_planilha(self.banco, P1208)
        cal, msg = app.importar_planilha(self.banco, P1208)
        self.assertIn("ja importada", msg)
        self.assertEqual(self.contar("medicoes"), 14)

    def test_ct18_resultado_final_por_instrumento(self):
        app.importar_planilha(self.banco, P1208)
        app.importar_planilha(self.banco, P1305)
        res = {r["codigo"]: (r["conformes"], r["nao_conformes"], r["inconclusivos"], r["resultado"])
               for r in self.banco.resumo_calibracoes()}
        self.assertEqual(res["703.1208"], (9, 4, 1, "REPROVADO"))
        self.assertEqual(res["703.1305"], (8, 0, 0, "APROVADO"))
        self.assertEqual(len(self.banco.resumo_calibracoes("APROVADO")), 1)
        self.assertEqual(len(self.banco.resumo_calibracoes("REPROVADO")), 1)

    def test_ct19_certificado_pdf_via_join(self):          # RF17
        app.importar_planilha(self.banco, P1208)
        cert = app.Certificado(self.banco.dados_certificado("703.1208"))
        caminho = cert.gerar_pdf(app.PASTA_CERT)
        self.assertEqual(cert.resultado, "REPROVADO")
        self.assertEqual(cert.tecnico, "Carlos Silva")
        self.assertTrue(os.path.getsize(caminho) > 1000)
        self.assertEqual(len(cert.hash_pdf), 64)

    def test_ct20_matricula_de_outro_tecnico(self):        # RN03 / ETL55
        app.importar_planilha(self.banco, P1208)                # T001 = Carlos Silva
        cal = app.ler_calibracao(P1305)
        cal.meta["matricula"] = "T001"                          # Ana Souza com matricula do Carlos
        with self.assertRaises(ValueError):
            self.banco.gravar_calibracao(cal)
        self.assertEqual(self.contar("equipamentos"), 1)        # rollback: nada do 703.1305

    def test_ct21_instrumento_inexistente(self):
        with self.assertRaises(ValueError):
            app.Certificado(self.banco.dados_certificado("999.9999"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
