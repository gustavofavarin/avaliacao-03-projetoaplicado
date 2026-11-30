"""
07_gerador_certificado.py - AV 04 (Projeto Aplicado I - Schulz S.A.)

MVP final: modulo integrado de Ingestao (ETL) + Motor de Emissao de Certificados.

Integra as entregas anteriores:
  AV 01 -> formato da Importacao MMC (DIMENSION, NOMINAL, +TOL, -TOL, MEAS 1, MEAS 2),
           regras de higienizacao (ETL01-ETL64) e regras de negocio (RN01-RN45)
  AV 02 -> modelo relacional (tecnico, equipamento, medicao) com tolerancia
           inferior/superior, valor obtido, unidade e status
  AV 03 -> classes de dominio (Tecnico, Equipamento) e persistencia (BancoDados),
           reaproveitadas aqui por heranca

Fluxo:
  1. Ingestao e saneamento: le a planilha de importacao (.xlsx/.csv), higieniza,
     valida e grava a calibracao inteira numa unica transacao no SQLite.
  2. Motor de certificados: SELECT com JOIN nas 3 tabelas, classifica cada parametro
     (CONFORME / NAO_CONFORME / INCONCLUSIVO) e o instrumento (APROVADO / REPROVADO),
     e gera o certificado em PDF.
  3. Interface: janela tkinter para o tecnico + modo --cli para testes.

Uso:
  python 07_gerador_certificado.py                      -> abre a interface
  python 07_gerador_certificado.py --cli importar ARQ   -> importa uma planilha
  python 07_gerador_certificado.py --cli certificados   -> emite todos os certificados
  python 07_gerador_certificado.py --cli listar         -> lista os resultados
  python 07_gerador_certificado.py --cli demo           -> importa os exemplos e emite tudo
"""
import csv
import hashlib
import importlib
import os
import re
import sqlite3
import sys
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

# ----------------------------------------------------------------------
# Reaproveita as classes da AV 03 (nome comeca com numero -> importlib)
# ----------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_av03 = importlib.import_module("04_classes")
Tecnico, Equipamento = _av03.Tecnico, _av03.Equipamento
BancoDados, ErroBanco = _av03.BancoDados, _av03.ErroBanco

VERSAO = "1.0.0"
EXEMPLOS = ("importacao_703.1208.xlsx", "importacao_703.1305.xlsx", "importacao_703.1410_com_erros.xlsx")


# ----------------------------------------------------------------------
# Pastas da aplicacao (funciona no .py e no .exe gerado pelo PyInstaller)
# ----------------------------------------------------------------------
def pasta_base():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def recurso(nome):
    """Planilha de exemplo: dentro do .exe (_MEIPASS) ou na pasta exemplos/ do projeto."""
    candidatos = [os.path.join(getattr(sys, "_MEIPASS", ""), "exemplos", nome),
                  os.path.join(pasta_base(), "exemplos", nome), os.path.join(pasta_base(), nome)]
    for c in candidatos:
        if os.path.exists(c):
            return c
    return candidatos[1]


BASE = pasta_base()
PASTA_DADOS = os.path.join(BASE, "dados")
PASTA_CERT = os.path.join(BASE, "certificados")
PASTA_LOGS = os.path.join(BASE, "logs")
CAMINHO_DB = os.path.join(PASTA_DADOS, "calibracao.db")


def garantir_pastas():
    for p in (PASTA_DADOS, PASTA_CERT, PASTA_LOGS):
        os.makedirs(p, exist_ok=True)


def log(msg):
    """Trilha simples em logs/execucao.log (RNF10)."""
    garantir_pastas()
    linha = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    with open(os.path.join(PASTA_LOGS, "execucao.log"), "a", encoding="utf-8") as f:
        f.write(linha + "\n")
    return linha


# ======================================================================
# DOMINIO (evolucao das classes da AV 03)
# ======================================================================
class TecnicoSolicitante(Tecnico):
    """Tecnico da AV 03 + e-mail (dicionario da AV 02)."""

    def __init__(self, matricula, nome, setor, email=None, id_tecnico=None):
        super().__init__(matricula, nome, setor, id_tecnico)
        self.email = email


class Instrumento(Equipamento):
    """Equipamento da AV 03 + modelo e numero de serie (dicionario da AV 02)."""

    def __init__(self, codigo_tag, descricao, fabricante, modelo=None, numero_serie=None,
                 id_equipamento=None):
        super().__init__(codigo_tag, descricao, fabricante, id_equipamento)
        self.modelo = modelo
        self.numero_serie = numero_serie


class MedicaoParametro:
    """
    Um parametro da MMC com duas repeticoes. A regra metrologica fica no dominio,
    como na AV 03, mas agora segue a AV 01:
      media = (MEAS 1 + MEAS 2) / 2                         (ETL39 / RN23)
      desvio padrao amostral, divisor n-1                    (ETL40 / RN24)
      erro = media - nominal                                 (ETL41 / RN25)
      LS = nominal + Tol+  |  LI = nominal + Tol- (com sinal) (ETL44-45 / RN29-30)
      CONFORME     se media + U <= LS e media - U >= LI       (RN31 / RN32)
      NAO_CONFORME se media > LS ou media < LI                (RN34)
      INCONCLUSIVO se a faixa media +- U cruza um limite      (RN33)
    Calculos em Decimal para nao depender de ponto flutuante (ETL32).
    """

    def __init__(self, codigo_parametro, parametro, nominal, tol_superior, tol_inferior,
                 medicoes, incerteza, fator_k, unidade="mm"):
        self.codigo_parametro = codigo_parametro
        self.parametro = parametro
        self.nominal = Decimal(nominal)
        self.tol_superior = Decimal(tol_superior)
        self.tol_inferior = Decimal(tol_inferior)
        self.medicoes = [Decimal(m) for m in medicoes]
        self.incerteza = Decimal(incerteza)
        self.fator_k = Decimal(fator_k)
        self.unidade = unidade
        if self.limite_inferior > self.limite_superior:
            raise ValueError("limite inferior maior que o superior (ETL46)")
        if self.incerteza < 0:
            raise ValueError("incerteza negativa (RN26)")
        if self.fator_k <= 0:
            raise ValueError("fator k deve ser positivo (RN27)")
        if not self.medicoes:
            raise ValueError("parametro sem medicoes")

    @property
    def media(self):
        return sum(self.medicoes) / Decimal(len(self.medicoes))

    @property
    def desvio_padrao(self):
        n = len(self.medicoes)
        if n < 2:
            return Decimal(0)
        m = self.media
        return (sum((x - m) ** 2 for x in self.medicoes) / Decimal(n - 1)).sqrt()

    @property
    def erro(self):
        return self.media - self.nominal

    @property
    def limite_superior(self):
        return self.nominal + self.tol_superior

    @property
    def limite_inferior(self):
        return self.nominal + self.tol_inferior

    @property
    def situacao(self):
        m, u = self.media, self.incerteza
        if m > self.limite_superior or m < self.limite_inferior:
            return "NAO_CONFORME"
        if m + u <= self.limite_superior and m - u >= self.limite_inferior:
            return "CONFORME"
        return "INCONCLUSIVO"


# ======================================================================
# 1) SANEAMENTO - regras de higienizacao da AV 01
# ======================================================================
class Saneador:
    NULOS = {"", "-", "--", "---", "null", "none", "nan", "n/a", "#n/a"}           # ETL12
    DATAS_SENTINELA = {"00/00/0000", "0000-00-00", "00/00/00"}                      # ETL23

    COLUNAS = {   # ETL06 / ETL19: cabecalho de origem -> nome canonico
        "dimension": "parametro", "dimensao": "parametro", "characteristic": "parametro",
        "caracteristica": "parametro", "parametro": "parametro",
        "nominal": "nominal", "valor_nominal": "nominal",
        "tol_mais": "tol_superior", "upper_tol": "tol_superior",
        "tolerancia_superior": "tol_superior",
        "tol_menos": "tol_inferior", "lower_tol": "tol_inferior", "tolerancia_inferior": "tol_inferior",
        "meas_1": "medicao_1", "meas1": "medicao_1", "medicao_1": "medicao_1", "medida_1": "medicao_1",
        "meas_2": "medicao_2", "meas2": "medicao_2", "medicao_2": "medicao_2", "medida_2": "medicao_2",
    }
    OBRIGATORIAS = ("parametro", "nominal", "tol_superior", "tol_inferior", "medicao_1", "medicao_2")  # ETL07

    METADADOS = {
        "codigo": "tag", "tag": "tag", "codigo_tag": "tag", "instrumento": "tag",
        "codigo_do_instrumento": "tag",
        "denominacao": "descricao", "descricao": "descricao", "descritivo": "descricao",
        "fabricante": "fabricante", "modelo": "modelo",
        "numero_de_serie": "numero_serie", "n_de_serie": "numero_serie", "no_de_serie": "numero_serie",
        "numero_serie": "numero_serie", "serie": "numero_serie",
        "tecnico": "tecnico", "tecnico_executante": "tecnico", "metrologista": "tecnico",
        "matricula": "matricula", "email": "email", "e_mail": "email", "setor": "setor",
        "data": "data", "data_da_calibracao": "data", "data_calibracao": "data", "date": "data",
        "unidade": "unidade", "unidade_de_medida": "unidade",
        "incerteza_expandida": "incerteza", "incerteza": "incerteza", "u": "incerteza",
        "fator_k": "fator_k", "k": "fator_k", "fator_de_abrangencia": "fator_k",
    }
    META_OBRIGATORIOS = ("tag", "descricao", "tecnico", "matricula", "data", "incerteza", "fator_k")
    UNIDADES = {"mm": "mm", "milimetro": "mm", "milimetros": "mm", "um": "µm", "µm": "µm",
                "micrometro": "µm", "grau": "grau", "graus": "grau", "°": "grau", "s": "s"}   # ETL35

    # ----- texto -----
    @staticmethod
    def corrigir_acento(s):
        """ETL16: acento corrompido (ex.: 'DiÃ¢metro' -> 'Diâmetro')."""
        if "Ã" in s or "Â" in s:
            try:
                return s.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                return s
        return s

    @classmethod
    def eh_nulo(cls, v):
        if v is None:
            return True
        s = str(v).strip().lower()
        return s in cls.NULOS or re.fullmatch(r"-+", s or "x") is not None

    @classmethod
    def texto(cls, v):
        """ETL09-ETL12 / ETL17: NFC, sem bordas, espacos unicos, sem controle."""
        if cls.eh_nulo(v):
            return None
        s = cls.corrigir_acento(unicodedata.normalize("NFC", str(v)))
        s = "".join(ch for ch in s if unicodedata.category(ch)[0] != "C" or ch == " ")
        s = re.sub(r"\s+", " ", s).strip()
        return s or None

    @staticmethod
    def chave(cab):
        c = "".join(ch for ch in unicodedata.normalize("NFKD", str(cab or ""))
                    if not unicodedata.combining(ch)).lower().strip()
        c = c.replace("+", " mais ").replace("-", " menos ") if c.strip() in ("+tol", "-tol", "+ tol", "- tol") else c
        c = re.sub(r"\(.*?\)", "", c)
        c = re.sub(r"[^a-z0-9]+", "_", c).strip("_")
        return c.replace("mais_tol", "tol_mais").replace("menos_tol", "tol_menos")

    @classmethod
    def nome_proprio(cls, v):
        s = cls.texto(v)
        if not s:
            return None
        if s.isupper() or s.islower():                     # ETL15: so ajusta se veio todo igual
            minusc = {"da", "de", "do", "das", "dos", "e"}
            s = " ".join(p.lower() if p.lower() in minusc else p.capitalize() for p in s.split())
        return s

    @classmethod
    def codigo(cls, v):
        """ETL14 / ETL57: maiusculo, sem espacos, preserva zeros, pontos e hifens."""
        s = cls.texto(v)
        if not s:
            return None
        s = re.sub(r"\s+", "", s).upper()
        return re.sub(r"[^A-Z0-9.\-_/]", "", s) or None

    # ----- numeros e datas -----
    @classmethod
    def decimal(cls, v):
        """ETL29-ETL33: virgula ou ponto -> Decimal; zero continua zero; texto -> erro."""
        if cls.eh_nulo(v):
            return None
        if isinstance(v, bool):
            raise ValueError(f"valor nao numerico: {v}")
        if isinstance(v, (int, float)):
            return Decimal(repr(v)) if isinstance(v, float) else Decimal(v)
        s = str(v).strip().replace(" ", "").replace("±", "")
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", ".")
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ValueError(f"valor nao numerico: '{v}'")
        if not d.is_finite():
            raise ValueError(f"valor nao finito: '{v}'")         # RN21
        return d

    @classmethod
    def data(cls, v):
        """ETL21 / ETL23 / ETL27."""
        if cls.eh_nulo(v):
            return None
        if isinstance(v, datetime):
            d = v.date()
        elif isinstance(v, date):
            d = v
        else:
            s = str(v).strip().split(" ")[0]
            if s in cls.DATAS_SENTINELA:
                raise ValueError(f"data invalida '{s}' (ETL23 / RN11)")
            d = None
            for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d.%m.%Y"):
                try:
                    d = datetime.strptime(s, fmt).date()
                    break
                except ValueError:
                    pass
            if d is None:
                raise ValueError(f"data invalida '{s}'")
        if d > date.today():
            raise ValueError(f"data futura {d.isoformat()} (ETL27)")
        return d.isoformat()

    @classmethod
    def unidade(cls, v):
        s = cls.texto(v)
        if not s:
            return "mm"
        return cls.UNIDADES.get(s.lower())


# ======================================================================
# Leitura da planilha de importacao (.xlsx / .csv)
# ======================================================================
def ler_linhas(caminho):
    """Devolve lista de (numero_linha, [celulas]) sem assumir linhas fixas (ETL05)."""
    ext = os.path.splitext(caminho)[1].lower()
    linhas = []
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(caminho, data_only=True, read_only=True)
        abas = {Saneador.chave(n): n for n in wb.sheetnames}
        ws = wb[abas.get("importacao", wb.sheetnames[0])]
        for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
            linhas.append((i, list(row)))
        wb.close()
    elif ext == ".csv":
        with open(caminho, encoding="utf-8-sig", newline="") as f:
            amostra = f.read(4096)
            f.seek(0)
            sep = ";" if amostra.count(";") >= amostra.count(",") else ","
            for i, row in enumerate(csv.reader(f, delimiter=sep), start=1):
                linhas.append((i, row))
    else:
        raise ValueError("Formato nao suportado. Use .xlsx ou .csv")
    return linhas


def hash_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


class Calibracao:
    """Resultado da leitura + saneamento de UMA planilha (um instrumento, uma data)."""

    def __init__(self, arquivo):
        self.arquivo = arquivo
        self.hash = None
        self.meta = {}
        self.parametros = []        # MedicaoParametro
        self.erros = []             # (local, mensagem)  -> bloqueiam a carga
        self.avisos = []            # transformacoes registradas

    @property
    def valida(self):
        return not self.erros


def ler_calibracao(caminho):
    """Extract + Transform + validacao. Nao grava nada (ETL60: sem carga parcial)."""
    cal = Calibracao(caminho)
    cal.hash = hash_arquivo(caminho)                                   # ETL01 / RN04
    linhas = ler_linhas(caminho)
    S = Saneador

    # localiza o cabecalho da tabela pelos nomes canonicos (ETL06)
    idx_cab, mapa = None, {}
    for n, row in linhas:
        cand = {S.COLUNAS.get(S.chave(c)): j for j, c in enumerate(row) if S.COLUNAS.get(S.chave(c))}
        if "parametro" in cand and "nominal" in cand:
            idx_cab, mapa = n, cand
            break
    if idx_cab is None:
        cal.erros.append(("arquivo", "tabela de medicoes nao encontrada (cabecalho DIMENSION/NOMINAL)"))
        return cal
    faltando = [c for c in S.OBRIGATORIAS if c not in mapa]
    if faltando:
        nomes = {"parametro": "DIMENSION", "nominal": "NOMINAL", "tol_superior": "+TOL",
                 "tol_inferior": "-TOL", "medicao_1": "MEAS 1", "medicao_2": "MEAS 2"}
        cal.erros.append((f"linha {idx_cab}", "coluna obrigatoria ausente: " +
                          ", ".join(nomes[c] for c in faltando) + " (ETL07 / RN06)"))
        return cal

    # metadados: pares rotulo | valor acima da tabela
    for n, row in linhas:
        if n >= idx_cab:
            break
        if len(row) >= 2 and row[0] not in (None, ""):
            campo = S.METADADOS.get(S.chave(row[0]))
            if campo:
                cal.meta[campo] = (n, row[1])

    m = {}
    for campo in ("tag", "descricao", "fabricante", "modelo", "numero_serie", "tecnico",
                  "matricula", "email", "setor", "data", "unidade", "incerteza", "fator_k"):
        n, bruto = cal.meta.get(campo, (None, None))
        local = f"linha {n}" if n else "cabecalho"
        try:
            if campo == "tag":
                m[campo] = S.codigo(bruto)
            elif campo == "matricula":
                m[campo] = S.codigo(bruto)
            elif campo == "tecnico":
                m[campo] = S.nome_proprio(bruto)
            elif campo == "email":
                e = S.texto(bruto)
                if e and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e):
                    cal.avisos.append((local, f"e-mail invalido ignorado: {e}"))
                    e = None
                m[campo] = e.lower() if e else None
            elif campo == "data":
                m[campo] = S.data(bruto)
            elif campo == "unidade":
                m[campo] = S.unidade(bruto)
                if m[campo] is None:
                    cal.erros.append((local, f"unidade fora do catalogo: {bruto} (ETL35)"))
            elif campo in ("incerteza", "fator_k"):
                m[campo] = S.decimal(bruto)
            else:
                m[campo] = S.texto(bruto)
        except ValueError as e:
            cal.erros.append((local, f"{campo}: {e}"))
            m[campo] = None
    for campo in S.META_OBRIGATORIOS:
        if m.get(campo) is None and not any(campo in msg for _, msg in cal.erros):
            cal.erros.append(("cabecalho", f"campo obrigatorio vazio: {campo} (RN08)"))
    if m.get("incerteza") is not None and m["incerteza"] < 0:
        cal.erros.append(("cabecalho", "incerteza expandida negativa (RN26)"))
    if m.get("fator_k") is not None and m["fator_k"] <= 0:
        cal.erros.append(("cabecalho", "fator k deve ser positivo (RN27)"))
    cal.meta = m

    # tabela de parametros
    seq = 0
    for n, row in linhas:
        if n <= idx_cab or all(S.eh_nulo(c) for c in row):
            continue

        def cel(col):
            j = mapa[col]
            return row[j] if j < len(row) else None

        nome = S.texto(cel("parametro"))
        if nome is None:
            cal.erros.append((f"linha {n}", "parametro (DIMENSION) vazio"))
            continue
        try:
            nominal = S.decimal(cel("nominal"))
            tsup = S.decimal(cel("tol_superior"))
            tinf = S.decimal(cel("tol_inferior"))
            meds = [S.decimal(cel("medicao_1")), S.decimal(cel("medicao_2"))]
        except ValueError as e:
            cal.erros.append((f"linha {n}", f"{nome}: {e} (ETL30)"))
            continue
        vazios = [r for r, v in zip(("NOMINAL", "+TOL", "-TOL", "MEAS 1", "MEAS 2"),
                                    (nominal, tsup, tinf, *meds)) if v is None]
        if vazios:
            cal.erros.append((f"linha {n}", f"{nome}: valor ausente em {', '.join(vazios)} (RN08)"))
            continue
        if tinf > 0:                                   # ETL43: -TOL vem sem sinal na planilha
            cal.avisos.append((f"linha {n}", f"{nome}: -TOL {tinf} convertido para -{tinf}"))
            tinf = -tinf
        seq += 1
        try:
            cal.parametros.append(MedicaoParametro(
                f"P{seq:02d}", nome, nominal, tsup, tinf, meds,
                m.get("incerteza") or 0, m.get("fator_k") or 1, m.get("unidade") or "mm"))
        except ValueError as e:
            cal.erros.append((f"linha {n}", f"{nome}: {e}"))
    if not cal.parametros and not cal.erros:
        cal.erros.append(("arquivo", "nenhum parametro encontrado"))
    return cal


# ======================================================================
# PERSISTENCIA - heranca da BancoDados da AV 03, esquema da AV 02
# ======================================================================
class BancoCertificados(BancoDados):
    """
    Tabelas tecnicos / equipamentos / medicoes (nomes do roteiro AV 04) com os
    campos do dicionario da AV 02 e os valores calculados da AV 01 (D53-D60).
    """

    def criar_tabelas(self):
        self._executar("""CREATE TABLE IF NOT EXISTS tecnicos (
            id_tecnico INTEGER PRIMARY KEY AUTOINCREMENT,
            nome       TEXT NOT NULL,
            matricula  TEXT NOT NULL UNIQUE,
            email      TEXT,
            setor      TEXT)""")
        self._executar("""CREATE TABLE IF NOT EXISTS equipamentos (
            id_equipamento INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo         TEXT NOT NULL UNIQUE,
            descricao      TEXT NOT NULL,
            fabricante     TEXT,
            modelo         TEXT,
            numero_serie   TEXT)""")
        self._executar("""CREATE TABLE IF NOT EXISTS medicoes (
            id_medicao          INTEGER PRIMARY KEY AUTOINCREMENT,
            id_tecnico          INTEGER NOT NULL,
            id_equipamento      INTEGER NOT NULL,
            codigo_parametro    TEXT NOT NULL,
            parametro           TEXT NOT NULL,
            valor_nominal       REAL NOT NULL,
            tolerancia_inferior REAL NOT NULL,
            tolerancia_superior REAL NOT NULL,
            medicao_1           REAL NOT NULL,
            medicao_2           REAL NOT NULL,
            valor_obtido        REAL NOT NULL,
            desvio_padrao       REAL NOT NULL,
            erro                REAL NOT NULL,
            incerteza_expandida REAL NOT NULL CHECK (incerteza_expandida >= 0),
            fator_k             REAL NOT NULL CHECK (fator_k > 0),
            unidade             TEXT NOT NULL,
            status              TEXT NOT NULL CHECK (status IN ('CONFORME','NAO_CONFORME','INCONCLUSIVO')),
            data_medicao        TEXT NOT NULL,
            arquivo_hash        TEXT NOT NULL,
            FOREIGN KEY (id_tecnico) REFERENCES tecnicos (id_tecnico)
                ON UPDATE CASCADE ON DELETE RESTRICT,
            FOREIGN KEY (id_equipamento) REFERENCES equipamentos (id_equipamento)
                ON UPDATE CASCADE ON DELETE RESTRICT,
            CHECK (tolerancia_inferior <= tolerancia_superior),
            UNIQUE (id_equipamento, data_medicao, codigo_parametro))""")
        self._executar("CREATE INDEX IF NOT EXISTS idx_medicao_tecnico ON medicoes (id_tecnico)")
        self._executar("CREATE INDEX IF NOT EXISTS idx_medicao_equipamento ON medicoes (id_equipamento)")

    def calibracao_existe(self, codigo, data_medicao, arquivo_hash):
        """ETL61: idempotencia por hash ou por instrumento + data."""
        r = self._executar(
            """SELECT 1 FROM medicoes m JOIN equipamentos e ON e.id_equipamento = m.id_equipamento
               WHERE m.arquivo_hash = ? OR (e.codigo = ? AND m.data_medicao = ?) LIMIT 1""",
            (arquivo_hash, codigo, data_medicao)).fetchone()
        return r is not None

    def gravar_calibracao(self, cal):
        """ETL60: uma unica transacao por calibracao (tudo ou nada)."""
        m = cal.meta
        tec = TecnicoSolicitante(m["matricula"], m["tecnico"], m.get("setor") or "Metrologia", m.get("email"))
        ins = Instrumento(m["tag"], m["descricao"], m.get("fabricante"), m.get("modelo"), m.get("numero_serie"))
        c = self.conn
        try:
            c.execute("BEGIN")
            r = c.execute("SELECT id_tecnico, nome FROM tecnicos WHERE matricula = ?", (tec.matricula,)).fetchone()
            if r:                                                  # ETL55: resolve por matricula e nome
                if r["nome"].lower() != tec.nome.lower():
                    raise ValueError(f"matricula {tec.matricula} pertence a {r['nome']}, nao a {tec.nome} (RN03)")
                tec.id_tecnico = r["id_tecnico"]
            else:
                tec.id_tecnico = c.execute(
                    "INSERT INTO tecnicos (nome, matricula, email, setor) VALUES (?,?,?,?)",
                    (tec.nome, tec.matricula, tec.email, tec.setor)).lastrowid
            r = c.execute("SELECT id_equipamento FROM equipamentos WHERE codigo = ?", (ins.codigo_tag,)).fetchone()
            if r:                                                  # ETL57: TAG identifica o instrumento
                ins.id_equipamento = r["id_equipamento"]
            else:
                ins.id_equipamento = c.execute(
                    """INSERT INTO equipamentos (codigo, descricao, fabricante, modelo, numero_serie)
                       VALUES (?,?,?,?,?)""",
                    (ins.codigo_tag, ins.descricao, ins.fabricante, ins.modelo, ins.numero_serie)).lastrowid
            for p in cal.parametros:
                c.execute("""INSERT INTO medicoes (id_tecnico, id_equipamento, codigo_parametro, parametro,
                               valor_nominal, tolerancia_inferior, tolerancia_superior, medicao_1, medicao_2,
                               valor_obtido, desvio_padrao, erro, incerteza_expandida, fator_k, unidade,
                               status, data_medicao, arquivo_hash)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (tec.id_tecnico, ins.id_equipamento, p.codigo_parametro, p.parametro,
                           float(p.nominal), float(p.tol_inferior), float(p.tol_superior),
                           float(p.medicoes[0]), float(p.medicoes[1]), float(p.media),
                           float(p.desvio_padrao), float(p.erro), float(p.incerteza), float(p.fator_k),
                           p.unidade, p.situacao, m["data"], cal.hash))
            c.execute("COMMIT")
        except (sqlite3.Error, ValueError) as e:
            c.execute("ROLLBACK")
            if isinstance(e, ValueError):
                raise
            raise ErroBanco(f"Falha ao gravar a calibracao: {e}") from e

    def dados_certificado(self, codigo, data_medicao=None):
        """SELECT relacional com JOIN nas 3 tabelas (motor de certificados)."""
        sql = """SELECT m.*, e.codigo, e.descricao, e.fabricante, e.modelo, e.numero_serie,
                        t.nome AS tecnico, t.matricula, t.email, t.setor
                 FROM medicoes m
                 JOIN equipamentos e ON e.id_equipamento = m.id_equipamento
                 JOIN tecnicos t     ON t.id_tecnico     = m.id_tecnico
                 WHERE e.codigo = ?
                   AND m.data_medicao = COALESCE(?, (SELECT MAX(m2.data_medicao) FROM medicoes m2
                                                     WHERE m2.id_equipamento = e.id_equipamento))
                 ORDER BY m.codigo_parametro"""
        return self._executar(sql, (codigo, data_medicao)).fetchall()

    def resumo_calibracoes(self, filtro="TODOS"):
        """Uma linha por calibracao (instrumento + data) com o resultado final."""
        sql = """SELECT e.codigo, e.descricao, m.data_medicao, t.nome AS tecnico,
                        COUNT(*) AS parametros,
                        SUM(m.status = 'CONFORME')     AS conformes,
                        SUM(m.status = 'NAO_CONFORME') AS nao_conformes,
                        SUM(m.status = 'INCONCLUSIVO') AS inconclusivos
                 FROM medicoes m
                 JOIN equipamentos e ON e.id_equipamento = m.id_equipamento
                 JOIN tecnicos t     ON t.id_tecnico     = m.id_tecnico
                 GROUP BY e.id_equipamento, m.data_medicao
                 ORDER BY e.codigo, m.data_medicao"""
        saida = []
        for r in self._executar(sql).fetchall():
            final = "APROVADO" if r["conformes"] == r["parametros"] else "REPROVADO"
            if filtro in ("TODOS", final):
                saida.append({**dict(r), "resultado": final})
        return saida


# ======================================================================
# Servico de ingestao (ETL)
# ======================================================================
def importar_planilha(banco, caminho):
    """Extract -> Transform -> Validate -> Load. Devolve (calibracao, mensagem)."""
    nome = os.path.basename(caminho)
    cal = ler_calibracao(caminho)
    if cal.valida and banco.calibracao_existe(cal.meta["tag"], cal.meta["data"], cal.hash):
        msg = (f"{nome}: calibracao de {cal.meta['tag']} em {cal.meta['data']} ja importada "
               "- nada foi gravado (ETL61)")
        log(msg)
        return cal, msg
    if cal.valida:
        try:
            banco.gravar_calibracao(cal)
        except (ValueError, ErroBanco) as e:
            cal.erros.append(("banco", str(e)))
    if cal.valida:
        c = sum(p.situacao == "CONFORME" for p in cal.parametros)
        msg = (f"{nome}: IMPORTADO - {cal.meta['tag']} | {len(cal.parametros)} parametros x 2 repeticoes | "
               f"{c} conformes | hash {cal.hash[:12]}")
    else:
        msg = f"{nome}: REJEITADO - {len(cal.erros)} erro(s), nada foi gravado (ETL60/ETL63)"
    log(msg)
    for local, a in cal.avisos:
        log(f"   aviso {local}: {a}")
    for local, e in cal.erros:
        log(f"   erro  {local}: {e}")
    return cal, msg


# ======================================================================
# 2) MOTOR DE EMISSAO DE CERTIFICADOS
# ======================================================================
SITUACAO_TXT = {"CONFORME": "Conforme", "NAO_CONFORME": "Não conforme", "INCONCLUSIVO": "Inconclusivo"}


def fmt(v, casas=3):
    """RN35: arredonda so na apresentacao, com virgula decimal."""
    return f"{v:.{casas}f}".replace(".", ",")


class Certificado:
    def __init__(self, linhas):
        if not linhas:
            raise ValueError("Instrumento sem medicoes registradas.")
        self.linhas = linhas
        p = linhas[0]
        self.codigo = p["codigo"]
        self.descricao = p["descricao"]
        self.fabricante = p["fabricante"] or "Não informado"
        self.modelo = p["modelo"] or "Não informado"
        self.numero_serie = p["numero_serie"] or "Não informado"
        self.tecnico, self.matricula, self.setor = p["tecnico"], p["matricula"], p["setor"]
        self.data_calibracao = p["data_medicao"]
        self.unidade = p["unidade"]
        self.incerteza, self.fator_k = p["incerteza_expandida"], p["fator_k"]
        self.conformes = sum(r["status"] == "CONFORME" for r in linhas)
        self.nao_conformes = sum(r["status"] == "NAO_CONFORME" for r in linhas)
        self.inconclusivos = sum(r["status"] == "INCONCLUSIVO" for r in linhas)
        self.resultado = "APROVADO" if self.conformes == len(linhas) else "REPROVADO"
        self.numero = f"CC-{self.data_calibracao[:4]}-{self.codigo}-{self.data_calibracao.replace('-', '')}"  # RN01
        self.emissao = date.today().isoformat()
        if self.emissao < self.data_calibracao:
            raise ValueError("data de emissao anterior a medicao (RN12)")
        self.hash_pdf = None

    @staticmethod
    def br(d):
        a, m, dd = d.split("-")
        return f"{dd}/{m}/{a}"

    def texto_resumo(self):
        return (f"{self.numero} | {self.codigo} - {self.descricao} | {len(self.linhas)} parametros: "
                f"{self.conformes} C, {self.nao_conformes} NC, {self.inconclusivos} INC | "
                f"RESULTADO: {self.resultado}")

    def gerar_pdf(self, pasta=None):
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        pasta = pasta or PASTA_CERT
        os.makedirs(pasta, exist_ok=True)
        caminho = os.path.join(pasta, f"{self.numero}_{self.resultado}.pdf")
        doc = SimpleDocTemplate(caminho, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                                topMargin=14 * mm, bottomMargin=14 * mm,
                                title=f"Certificado {self.numero}", author="Schulz S.A. - MVP",
                                creator=f"Schulz_Calibracao v{VERSAO}")
        st = getSampleStyleSheet()
        normal = ParagraphStyle("n", parent=st["Normal"], fontSize=9, leading=12)
        peq = ParagraphStyle("p", parent=normal, fontSize=7.5, leading=9.5, textColor=colors.grey)
        azul = colors.HexColor("#0B3D6E")
        verde, vermelho, laranja = colors.HexColor("#1E7B34"), colors.HexColor("#B3261E"), colors.HexColor("#B26A00")
        cor_res = verde if self.resultado == "APROVADO" else vermelho
        W = 182 * mm

        el = []
        cab = Table([[Paragraph("<b>SCHULZ S.A.</b><br/><font size=8>Laboratório de Metrologia</font>",
                                ParagraphStyle("h", parent=normal, textColor=colors.white, fontSize=13, leading=16)),
                      Paragraph(f"<b>CERTIFICADO DE CALIBRAÇÃO</b><br/><font size=8>Nº {self.numero}</font>",
                                ParagraphStyle("h2", parent=normal, textColor=colors.white, alignment=2,
                                               fontSize=12, leading=15))]], colWidths=[W * 0.45, W * 0.55])
        cab.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), azul), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        el += [cab, Spacer(1, 4 * mm)]

        def bloco(titulo, pares, col1=42 * mm):
            dados = [[Paragraph(f"<b>{titulo}</b>", normal), "", "", ""]]
            for i in range(0, len(pares), 2):
                lin = []
                for k, v in pares[i:i + 2]:
                    lin += [Paragraph(f"<b>{k}</b>", normal), Paragraph(str(v), normal)]
                dados.append(lin + [""] * (4 - len(lin)))
            t = Table(dados, colWidths=[col1, W / 2 - col1, col1, W / 2 - col1])
            t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")),
                                   ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C4D2")),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            return t

        el += [bloco("1. Identificação do instrumento", [
            ("Código (TAG)", self.codigo), ("Denominação", self.descricao),
            ("Fabricante", self.fabricante), ("Modelo", self.modelo),
            ("Nº de série", self.numero_serie), ("Unidade", self.unidade)]), Spacer(1, 3 * mm)]
        el += [bloco("2. Execução", [
            ("Técnico executante", self.tecnico), ("Matrícula", self.matricula),
            ("Data da calibração", self.br(self.data_calibracao)), ("Data de emissão", self.br(self.emissao))]),
               Spacer(1, 4 * mm)]

        cab_t = ["Cód.", "Parâmetro", "Nominal", "Tol −", "Tol +", "Medição 1", "Medição 2",
                 "Média", "Erro", "Situação"]
        tab = [cab_t]
        for r in self.linhas:
            tab.append([r["codigo_parametro"], Paragraph(r["parametro"], ParagraphStyle("c", parent=normal, fontSize=7.5, leading=9)),
                        fmt(r["valor_nominal"]), fmt(r["tolerancia_inferior"]), fmt(r["tolerancia_superior"]),
                        fmt(r["medicao_1"], 4), fmt(r["medicao_2"], 4), fmt(r["valor_obtido"], 4),
                        fmt(r["erro"], 4), SITUACAO_TXT[r["status"]]])
        larg = [11, 37, 17, 14, 14, 17, 17, 17, 16, 22]
        t = Table(tab, colWidths=[x * mm for x in larg], repeatRows=1)
        est = [("BACKGROUND", (0, 0), (-1, 0), azul), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 7.5),
               ("ALIGN", (2, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
               ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C4D2"))]
        for i, r in enumerate(self.linhas, start=1):
            c = {"CONFORME": verde, "NAO_CONFORME": vermelho, "INCONCLUSIVO": laranja}[r["status"]]
            est += [("TEXTCOLOR", (9, i), (9, i), c), ("FONTNAME", (9, i), (9, i), "Helvetica-Bold")]
        t.setStyle(TableStyle(est))
        el += [Paragraph(f"<b>3. Resultados das medições</b> (valores em {self.unidade})", normal),
               Spacer(1, 2 * mm), t, Spacer(1, 4 * mm)]

        res = Table([[Paragraph(f"<b>RESULTADO FINAL: {self.resultado}</b>",
                                ParagraphStyle("r", parent=normal, fontSize=14, leading=18, alignment=1,
                                               textColor=colors.white))]], colWidths=[W])
        res.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), cor_res),
                                 ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        el += [res, Spacer(1, 2 * mm),
               Paragraph(f"{len(self.linhas)} parâmetro(s): {self.conformes} conforme(s), "
                         f"{self.nao_conformes} não conforme(s), {self.inconclusivos} inconclusivo(s).", normal),
               Spacer(1, 3 * mm),
               Paragraph("<b>4. Critério de aceitação:</b> média das duas medições comparada aos limites "
                         "LS = nominal + Tol+ e LI = nominal + Tol− (tolerância inferior com sinal). "
                         "<b>Conforme</b> quando média + U ≤ LS e média − U ≥ LI; <b>não conforme</b> quando a média "
                         "está fora dos limites; <b>inconclusivo</b> quando a faixa média ± U cruza um limite. "
                         "O instrumento é APROVADO somente se todos os parâmetros forem conformes; parâmetro "
                         "inconclusivo exige decisão documentada antes da liberação.", normal),
               Spacer(1, 2 * mm),
               Paragraph(f"<b>5. Incerteza de medição:</b> a incerteza expandida U = {fmt(self.incerteza)} "
                         f"{self.unidade} foi declarada com fator de abrangência k = {fmt(self.fator_k, 2)}, "
                         "para um nível de confiança de aproximadamente 95 %.", normal),
               Spacer(1, 12 * mm),
               Paragraph("_______________________________________<br/>Signatário autorizado - Metrologia Schulz S.A.",
                         ParagraphStyle("ass", parent=normal, alignment=1)),
               Spacer(1, 6 * mm),
               Paragraph(f"Documento gerado automaticamente pelo MVP Schulz_Calibracao v{VERSAO} a partir do banco "
                         "SQLite. Valores arredondados apenas para exibição; a aceitação usa a precisão integral.",
                         peq)]
        doc.build(el)
        self.hash_pdf = hash_arquivo(caminho)                      # RN41 / RF17-B
        return caminho


def emitir_certificado(banco, codigo, data_medicao=None):
    cert = Certificado(banco.dados_certificado(Saneador.codigo(codigo) or "", data_medicao))
    caminho = cert.gerar_pdf()
    log(f"Certificado emitido: {cert.texto_resumo()} | sha256 {cert.hash_pdf[:16]}")
    return cert, caminho


def emitir_todos(banco):
    emitidos = []
    linhas_csv = []
    for r in banco.resumo_calibracoes():
        cert, caminho = emitir_certificado(banco, r["codigo"], r["data_medicao"])
        emitidos.append((cert, caminho))
        linhas_csv.append([cert.numero, cert.codigo, cert.descricao, cert.data_calibracao, len(cert.linhas),
                           cert.conformes, cert.nao_conformes, cert.inconclusivos, cert.resultado,
                           os.path.basename(caminho), cert.hash_pdf])
    with open(os.path.join(PASTA_CERT, "resumo_resultados.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Certificado", "TAG", "Denominacao", "Data", "Parametros", "Conformes", "Nao conformes",
                    "Inconclusivos", "Resultado", "Arquivo", "SHA-256 do PDF"])
        w.writerows(linhas_csv)
    return emitidos


def abrir_banco(caminho=None):
    garantir_pastas()
    banco = BancoCertificados(caminho or CAMINHO_DB)
    banco.criar_tabelas()
    return banco


def abrir_arquivo(caminho):
    try:
        if sys.platform.startswith("win"):
            os.startfile(caminho)
        elif sys.platform == "darwin":
            os.system(f'open "{caminho}"')
        else:
            os.system(f'xdg-open "{caminho}" >/dev/null 2>&1 &')
    except OSError:
        pass


# ======================================================================
# 3) INTERFACE GRAFICA (tkinter)
# ======================================================================
def iniciar_interface():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    banco = abrir_banco()
    root = tk.Tk()
    root.title(f"Schulz S.A. - Emissão de Certificados de Calibração (MVP v{VERSAO})")
    root.geometry("1120x640")
    root.minsize(900, 520)
    est = ttk.Style()
    try:
        est.theme_use("clam")
    except tk.TclError:
        pass
    est.configure("Treeview", rowheight=24)
    est.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    topo = tk.Frame(root, bg="#0B3D6E")
    topo.pack(fill="x")
    tk.Label(topo, text="SCHULZ S.A.  |  Certificados de Calibração", bg="#0B3D6E", fg="white",
             font=("Segoe UI", 14, "bold"), padx=12, pady=8).pack(side="left")

    barra = ttk.Frame(root, padding=8)
    barra.pack(fill="x")
    filtro = tk.StringVar(value="TODOS")

    cols = ("tag", "desc", "data", "tec", "par", "c", "nc", "inc", "res")
    tit = ("TAG", "Instrumento", "Data", "Técnico", "Parâm.", "Conf.", "Não conf.", "Inconcl.", "Resultado")
    larg = (90, 220, 95, 170, 60, 55, 75, 70, 110)
    tree = ttk.Treeview(root, columns=cols, show="headings", selectmode="extended")
    for c, t, w in zip(cols, tit, larg):
        tree.heading(c, text=t)
        tree.column(c, width=w, anchor="w" if c in ("desc", "tec") else "center")
    tree.tag_configure("APROVADO", foreground="#1E7B34")
    tree.tag_configure("REPROVADO", foreground="#B3261E")
    tree.pack(fill="both", expand=True, padx=8)

    status_txt = tk.StringVar(value="Pronto.")
    logbox = tk.Text(root, height=8, font=("Consolas", 9), bg="#F4F6F9", relief="flat")
    logbox.pack(fill="x", padx=8, pady=(6, 0))
    ttk.Label(root, textvariable=status_txt, padding=6).pack(fill="x")

    def escrever(msg):
        logbox.insert("end", msg + "\n")
        logbox.see("end")

    def atualizar():
        tree.delete(*tree.get_children())
        for r in banco.resumo_calibracoes(filtro.get()):
            tree.insert("", "end", iid=f"{r['codigo']}|{r['data_medicao']}", tags=(r["resultado"],),
                        values=(r["codigo"], r["descricao"], Certificado.br(r["data_medicao"]), r["tecnico"],
                                r["parametros"], r["conformes"], r["nao_conformes"], r["inconclusivos"],
                                r["resultado"]))
        todos = banco.resumo_calibracoes()
        ap = sum(r["resultado"] == "APROVADO" for r in todos)
        status_txt.set(f"{len(todos)} calibração(ões) no banco | {ap} aprovada(s) | {len(todos) - ap} reprovada(s)")

    def processar(arquivos):
        for arq in arquivos:
            try:
                cal, msg = importar_planilha(banco, arq)
            except Exception as e:
                escrever(f"{os.path.basename(arq)}: erro ao ler - {e}")
                continue
            escrever(msg)
            for local, a in cal.avisos:
                escrever(f"   aviso {local}: {a}")
            for local, e in cal.erros:
                escrever(f"   ERRO  {local}: {e}")
            if cal.erros:
                messagebox.showwarning("Planilha rejeitada",
                                       f"{os.path.basename(arq)}\n\nNada foi gravado. Corrija e importe de novo:\n\n" +
                                       "\n".join(f"- {l}: {e}" for l, e in cal.erros[:12]))
        atualizar()

    def importar():
        arqs = filedialog.askopenfilenames(title="Selecione a(s) planilha(s) de importação",
                                           filetypes=[("Planilhas", "*.xlsx *.xlsm *.csv"), ("Todos", "*.*")])
        if arqs:
            processar(arqs)

    def gerar_selecionados():
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione ao menos uma calibração na lista.")
            return
        ultimo = None
        for iid in sel:
            codigo, data_m = iid.split("|")
            try:
                cert, caminho = emitir_certificado(banco, codigo, data_m)
                escrever(f"Certificado {cert.numero}: {cert.resultado}")
                ultimo = (cert, caminho)
            except Exception as e:
                escrever(f"Erro ao emitir {codigo}: {e}")
        if ultimo:
            cert, caminho = ultimo
            if messagebox.askyesno(f"Resultado: {cert.resultado}",
                                   f"{cert.numero}\n{cert.codigo} - {cert.descricao}\n\n"
                                   f"Conformes: {cert.conformes}\nNão conformes: {cert.nao_conformes}\n"
                                   f"Inconclusivos: {cert.inconclusivos}\n\nRESULTADO: {cert.resultado}"
                                   "\n\nAbrir o certificado agora?"):
                abrir_arquivo(caminho)

    def gerar_todos():
        try:
            emitidos = emitir_todos(banco)
        except Exception as e:
            messagebox.showerror("Erro", str(e))
            return
        for cert, _ in emitidos:
            escrever(f"Certificado {cert.numero}: {cert.resultado}")
        messagebox.showinfo("Certificados", f"{len(emitidos)} certificado(s) gerado(s) em:\n{PASTA_CERT}")

    def carregar_exemplo():
        processar([recurso(n) for n in EXEMPLOS])

    ttk.Button(barra, text="1. Importar planilha...", command=importar).pack(side="left", padx=3)
    ttk.Button(barra, text="2. Gerar certificado (selecionados)", command=gerar_selecionados).pack(side="left", padx=3)
    ttk.Button(barra, text="Gerar todos", command=gerar_todos).pack(side="left", padx=3)
    ttk.Button(barra, text="Abrir pasta de certificados", command=lambda: abrir_arquivo(PASTA_CERT)).pack(side="left", padx=3)
    ttk.Button(barra, text="Carregar exemplos", command=carregar_exemplo).pack(side="left", padx=3)
    ttk.Label(barra, text="Filtro:").pack(side="left", padx=(14, 3))
    cb = ttk.Combobox(barra, textvariable=filtro, values=("TODOS", "APROVADO", "REPROVADO"), width=13, state="readonly")
    cb.pack(side="left")
    cb.bind("<<ComboboxSelected>>", lambda _e: atualizar())
    tree.bind("<Double-1>", lambda _e: gerar_selecionados())

    escrever(log(f"Aplicação iniciada. Banco: {CAMINHO_DB}"))
    atualizar()

    def fechar():
        banco.fechar()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", fechar)
    root.mainloop()


# ======================================================================
# Modo linha de comando (testes / automacao)
# ======================================================================
def imprimir_importacao(cal, msg):
    print(msg)
    for local, a in cal.avisos:
        print(f"   aviso {local}: {a}")
    for local, e in cal.erros:
        print(f"   ERRO  {local}: {e}")


def modo_cli(args):
    banco = abrir_banco()
    try:
        cmd = args[0] if args else "listar"
        if cmd == "importar" and len(args) > 1:
            for arq in args[1:]:
                imprimir_importacao(*importar_planilha(banco, arq))
        elif cmd == "certificados":
            for cert, caminho in emitir_todos(banco):
                print(f"{cert.texto_resumo()}\n    -> {caminho}")
        elif cmd == "demo":
            for nome in EXEMPLOS:
                imprimir_importacao(*importar_planilha(banco, recurso(nome)))
            print()
            for cert, caminho in emitir_todos(banco):
                print(cert.texto_resumo())
        print(f"\n{'TAG':<10} {'INSTRUMENTO':<28} {'DATA':<11} {'PAR':>3} {'C':>3} {'NC':>3} {'INC':>3}  RESULTADO")
        print("-" * 78)
        for r in banco.resumo_calibracoes():
            print(f"{r['codigo']:<10} {r['descricao'][:28]:<28} {r['data_medicao']:<11} {r['parametros']:>3} "
                  f"{r['conformes']:>3} {r['nao_conformes']:>3} {r['inconclusivos']:>3}  {r['resultado']}")
        return 0
    except (ErroBanco, ValueError, OSError) as e:
        print("ERRO:", e)
        log(f"ERRO CLI: {e}")
        return 1
    finally:
        banco.fechar()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--cli":
        sys.exit(modo_cli(sys.argv[2:]))
    iniciar_interface()
