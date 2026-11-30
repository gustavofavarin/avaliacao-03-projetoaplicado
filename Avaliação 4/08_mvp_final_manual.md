# MVP Final e Manual do Usuário (AV 04) – Projeto Aplicado I – Schulz S.A.

**Unidade Curricular:** Projeto Aplicado I – UniSENAI | **Docentes:** Prof. MSc. Hugo Menezes Barra e Prof. Rodrigo Losina
**Empresa parceira:** Schulz S.A. | **Tema:** Automação da emissão de certificados de calibração
**Equipe:** Nicolas Felippe da Rocha, Gustavo Sorato Favarin, Luiz Carlos Pinto, Joane de Paula Pontes Palmeira e Vinicius Kirchner Cardoso
**Linguagem:** Python 3 (mantida da AV 03) | **Versão do MVP:** 1.0.0
**Arquivos desta entrega:** `07_gerador_certificado.py`, `Schulz_Calibracao.exe` + `build_exe.bat`, `08_mvp_final_manual.md`

---

## 1. O que foi entregue

Nesta entrega juntamos o que foi feito nas etapas anteriores em um programa que o técnico de metrologia consegue abrir com dois cliques, sem precisar do VS Code ou do terminal.

Da AV 01 usamos o formato da planilha de Importação da MMC (colunas DIMENSION, NOMINAL, +TOL, -TOL, MEAS 1 e MEAS 2), as regras de higienização e as regras de negócio. Da AV 02 veio o modelo do banco, com tolerância inferior e superior, unidade e status. Da AV 03 reaproveitamos as classes Tecnico, Equipamento e BancoDados, usando herança.

O programa faz três coisas: importa a planilha da MMC e grava os dados no SQLite (ou recusa a planilha inteira se encontrar erro), calcula a situação de cada parâmetro (conforme, não conforme ou inconclusivo) e o resultado do instrumento (APROVADO ou REPROVADO), e gera o certificado de calibração em PDF.

---

## 2. Arquitetura final integrada

### 2.1 Fluxo ponta a ponta

![Fluxo ponta a ponta](docs/img/00_fluxo_ponta_a_ponta.png)

### 2.2 Módulos e responsabilidades

| Componente | Origem | Responsabilidade |
|---|---|---|
| `Tecnico`, `Equipamento`, `BancoDados`, `ErroBanco` | `04_classes.py` (AV 03) | Domínio, conexão SQLite e tratamento de erros |
| `TecnicoSolicitante(Tecnico)` | `07` (herança) | Acrescenta o e-mail (dicionário da AV 02) |
| `Instrumento(Equipamento)` | `07` (herança) | Acrescenta modelo e número de série (AV 02) |
| `BancoCertificados(BancoDados)` | `07` (herança) | Cria o esquema final, grava uma transação por calibração e faz as consultas com JOIN |
| `MedicaoParametro` | `07` | Regra metrológica da AV 01: média, desvio, erro, LI/LS e situação |
| `Saneador`, `ler_calibracao()`, `importar_planilha()` | `07` | ETL: extrair, higienizar, validar e carregar |
| `Certificado` | `07` | Monta e gera o PDF a partir do JOIN |
| `iniciar_interface()` / `modo_cli()` | `07` | Janela tkinter e modo linha de comando |

### 2.3 Banco de dados (modelo da AV 02)

As tabelas usam os nomes do roteiro (`tecnicos`, `equipamentos` e `medicoes`) com os campos do dicionário da AV 02. Também foram acrescentados os valores calculados que a AV 01 define para a medição (D53–D60).

| Tabela | Campos |
|---|---|
| `tecnicos` | `id_tecnico` PK, `nome`, `matricula` UNIQUE, `email`, `setor` |
| `equipamentos` | `id_equipamento` PK, `codigo` (TAG) UNIQUE, `descricao`, `fabricante`, `modelo`, `numero_serie` |
| `medicoes` | `id_medicao` PK, `id_tecnico` FK, `id_equipamento` FK, `codigo_parametro`, `parametro`, `valor_nominal`, `tolerancia_inferior`, `tolerancia_superior`, `medicao_1`, `medicao_2`, `valor_obtido` (média), `desvio_padrao`, `erro`, `incerteza_expandida`, `fator_k`, `unidade`, `status`, `data_medicao`, `arquivo_hash` |

Restrições do banco:

- `CHECK (tolerancia_inferior <= tolerancia_superior)`
- `CHECK (status IN ('CONFORME','NAO_CONFORME','INCONCLUSIVO'))`
- `CHECK (incerteza_expandida >= 0)` e `CHECK (fator_k > 0)`
- `UNIQUE (id_equipamento, data_medicao, codigo_parametro)`
- Chaves estrangeiras com `ON DELETE RESTRICT`

### 2.4 Regras de higienização aplicadas (AV 01)

| Regra | O que o sistema faz | Exemplo |
|---|---|---|
| ETL01 / RN04 | Calcula o SHA-256 do arquivo antes de tratar | hash gravado em `arquivo_hash` |
| ETL05 / ETL06 | Localiza o cabeçalho pelos nomes canônicos, sem depender de linha fixa | tabela pode começar em qualquer linha |
| ETL07 / RN06 | Rejeita o arquivo sem DIMENSION, NOMINAL, +TOL, -TOL, MEAS 1 ou MEAS 2 | “coluna obrigatória ausente: MEAS 2” |
| ETL19 / A19 | Aceita cabeçalho em português ou inglês | `Characteristic`, `Upper Tol` e `Meas1` são reconhecidos |
| ETL09–ETL11 | Aplica Unicode NFC, tira espaços das bordas e repetidos | `Dispositivo  de controle` → `Dispositivo de controle` |
| ETL12 / RN08 | Trata vazio, espaço e traços como nulo; traço não preenche campo obrigatório | Modelo `-` → nulo; Matrícula `-` → rejeitada |
| ETL14 / ETL57 | Põe códigos em maiúsculas, preservando pontos e zeros | ` 703.1208 ` → `703.1208`; `t001` → `T001` |
| ETL15 | Padroniza nome próprio digitado todo em maiúsculas ou minúsculas | `CARLOS SILVA` → `Carlos Silva` |
| ETL16 | Corrige acento corrompido | `DiÃ¢metro 1` → `Diâmetro 1` |
| ETL17 | Remove caracteres de controle | - |
| ETL21 / ETL23 / ETL27 | Converte para AAAA-MM-DD; rejeita `00/00/0000` e datas futuras | `00/00/0000` → erro |
| ETL29 / ETL30 / RN09 | Aceita vírgula ou ponto; texto em campo numérico é erro; zero continua zero | `12,1052` → 12.1052; `abc` → erro |
| ETL32 | Calcula em `Decimal`, sem erro de ponto flutuante | média − U = LI é avaliado corretamente |
| ETL35 | Confere a unidade contra um catálogo (mm, µm, grau, s) | - |
| ETL43 | Guarda a tolerância inferior com sinal; `-TOL` digitado sem sinal é convertido e registrado como aviso | `-TOL 0,050` → −0,050 |
| ETL46 | Rejeita limite inferior maior que o superior | +TOL −0,1 e −TOL 0 → erro |
| ETL55 / RN03 | Identifica o técnico pela matrícula e pelo nome; matrícula de outra pessoa bloqueia a carga | - |
| ETL60 | Grava a calibração numa única transação: ou entra inteira ou não entra nada | - |
| ETL61 | Não importa a mesma calibração duas vezes (mesmo hash, ou mesmo instrumento e data) | “já importada” |
| ETL63 | Lista os erros com linha de origem e motivo | “linha 15: Diâmetro 1: valor não numérico” |

### 2.5 Regra metrológica (AV 01 – RN23 a RN35)

Para cada parâmetro, com as duas repetições da MMC:

- Média = (MEAS 1 + MEAS 2) / 2. Desvio padrão amostral, com divisor n − 1. Erro = média − nominal.
- LS = nominal + Tol+ e LI = nominal + Tol−, com a tolerância inferior mantendo o sinal negativo.
- CONFORME: média + U ≤ LS e média − U ≥ LI.
- NÃO CONFORME: média > LS ou média < LI.
- INCONCLUSIVO: a média está dentro dos limites, mas a faixa média ± U cruza um deles. A RN33 exige decisão documentada nesse caso.
- Resultado do instrumento: APROVADO só quando todos os parâmetros são conformes. Qualquer parâmetro não conforme ou inconclusivo deixa o instrumento REPROVADO até haver revisão.

Correção da anomalia A08: a planilha antiga calculava o limite inferior como nominal − Tol−. Como a tolerância já é negativa, o limite subia e diâmetros corretos eram reprovados. O MVP usa nominal + Tol−. No exemplo, o parâmetro *Diâmetro 3* (nominal 16,000, Tol− −0,050, média 15,9897) sai conforme (caso de teste CT11).

Arredondamento: o certificado mostra os valores arredondados, mas a aceitação usa a precisão integral (RN35). A nota de incerteza traz os valores reais de U e k, sem os marcadores XX/YY (RN36).

### 2.6 Estrutura de pastas em execução

```
Schulz_Calibracao.exe
dados/calibracao.db               ← banco SQLite (criado automaticamente)
certificados/*.pdf                ← certificados emitidos
certificados/resumo_resultados.csv
logs/execucao.log                 ← importações, avisos, erros e emissões
```

---

## 3. Guia de geração do executável (build)

### 3.1 Pré-requisitos

- Windows 10/11 com Python 3.10 ou superior instalado pelo python.org, marcando “Add Python to PATH”. O instalador oficial já inclui o tkinter.
- As dependências ficam em `requirements.txt`: `openpyxl`, `reportlab` e `pyinstaller`.

### 3.2 Build automático

Na pasta do projeto, dê dois cliques em `build_exe.bat`, ou rode `.\build_exe.bat` no terminal do VS Code. O script faz cinco etapas:

1. cria o ambiente virtual `.venv`;
2. instala as dependências;
3. roda os 21 testes automatizados e interrompe o build se algum falhar;
4. compila com o PyInstaller;
5. monta a pasta `entrega_exe\` e roda `Schulz_Calibracao.exe --cli demo`, que gera os certificados de teste.

### 3.3 Comando de compilação

```bat
pyinstaller --noconfirm --clean --onefile --windowed --name Schulz_Calibracao ^
  --paths . --hidden-import 04_classes ^
  --add-data "04_classes.py;." --add-data "exemplos;exemplos" ^
  --exclude-module ssl --exclude-module unittest ... (lista completa no build_exe.bat) ^
  07_gerador_certificado.py
```

- `--onefile`: gera um único `.exe` e não exige instalar nada na máquina do técnico.
- `--windowed`: abre só a janela, sem console.
- `--hidden-import 04_classes`: o módulo da AV 03 é importado com `importlib`, porque o nome começa com número, e o PyInstaller não detecta esse import sozinho.
- `--add-data "exemplos;exemplos"`: embute as planilhas de exemplo do botão “Carregar exemplos”.
- `--exclude-module`: deixa de fora bibliotecas que o programa não usa (SSL, testes, codificações asiáticas e os formatos de imagem da Pillow que o reportlab não precisa). Com isso o executável caiu de cerca de 24 MB para cerca de 16 MB, abaixo do limite de 20 MB do AVA.

### 3.4 Evidência de build

O executável foi gerado no Windows com o build_exe.bat. Os 21 testes passaram, o PyInstaller terminou com "Build complete!" e, na etapa 5, o próprio Schulz_Calibracao.exe rodou em modo demo. O registro abaixo é do arquivo logs/execucao.log criado pelo executável:

```
importacao_703.1208.xlsx: IMPORTADO - 703.1208 | 14 parametros x 2 repeticoes | 9 conformes
   aviso linha 27: Distância C-D: -TOL 0.050 convertido para -0.050
importacao_703.1305.xlsx: IMPORTADO - 703.1305 | 8 parametros x 2 repeticoes | 8 conformes
importacao_703.1410_com_erros.xlsx: REJEITADO - 4 erro(s), nada foi gravado (ETL60/ETL63)
   erro  linha 9: data: data invalida '00/00/0000' (ETL23 / RN11)
   erro  cabecalho: campo obrigatorio vazio: matricula (RN08)
   erro  linha 15: Diâmetro 1: valor nao numerico: 'abc' (ETL30)
   erro  linha 16: Diâmetro 2: limite inferior maior que o superior (ETL46)
Certificado emitido: CC-2026-703.1208-20260826 | 14 parametros: 9 C, 4 NC, 1 INC | RESULTADO: REPROVADO
Certificado emitido: CC-2026-703.1305-20261110 | 8 parametros: 8 C, 0 NC, 0 INC | RESULTADO: APROVADO
```

---

## 4. Manual do usuário (técnico de metrologia)

### 4.1 Preparar a planilha

Use a planilha de Importação no formato da MMC. Ela tem duas partes: o cabeçalho, com pares “rótulo | valor” nas colunas A e B, e logo abaixo a tabela de parâmetros. Se o arquivo tiver uma aba chamada *Importacao*, ela é usada; senão, a primeira aba. As planilhas da pasta `exemplos/` servem de modelo.

| Cabeçalho (coluna A) | Obrigatório | Exemplo |
|---|---|---|
| Código (TAG) | sim | 703.1208 |
| Denominação | sim | Dispositivo de controle |
| Fabricante / Modelo / Nº de série | não | Schulz S.A. / DC-02 / SN-00458 |
| Técnico executante | sim | Carlos Silva |
| Matrícula | sim | T001 |
| E-mail / Setor | não | carlos.silva@schulz.com.br / Metrologia |
| Data | sim | 26/08/2026 |
| Unidade | não (padrão mm) | mm |
| Incerteza expandida (U) | sim | 0,002 |
| Fator k | sim | 2 |

Na tabela de parâmetros, todas as colunas são obrigatórias: `DIMENSION | NOMINAL | +TOL | -TOL | MEAS 1 | MEAS 2`. Os nomes em inglês do relatório MMC também são aceitos: `Characteristic`, `Upper Tol`, `Lower Tol`, `Meas1` e `Meas2`.

### 4.2 Passo a passo

**Passo 1 – Abrir o sistema.** Dê dois cliques em `Schulz_Calibracao.exe`. Na primeira vez, as pastas `dados`, `certificados` e `logs` são criadas ao lado do executável.

**Passo 2 – Importar a planilha.** Clique em **“1. Importar planilha...”** e escolha um ou mais arquivos. Se a planilha tiver algum problema, aparece a lista de erros com a linha de origem e **nada é gravado**. Corrija a planilha e importe de novo. Para conhecer o sistema sem uma planilha própria, use **“Carregar exemplos”**.

![Planilha rejeitada](docs/img/02_planilha_rejeitada.png)

**Passo 3 – Conferir a lista.** Cada linha é uma calibração, com as contagens de parâmetros conformes, não conformes e inconclusivos. Verde indica APROVADO e vermelho, REPROVADO. O **Filtro** mostra só os aprovados ou só os reprovados.

![Tela principal](docs/img/01_tela_principal.png)

**Passo 4 – Emitir o certificado.** Selecione uma ou mais linhas e clique em **“2. Gerar certificado (selecionados)”**, ou dê dois cliques na linha. O sistema mostra o resultado e pergunta se você quer abrir o PDF.

![Resultado da emissão](docs/img/03_resultado_certificado.png)

**Passo 5 – Gerar todos.** O botão **“Gerar todos”** emite todos os certificados e atualiza o arquivo `certificados/resumo_resultados.csv`, que traz o hash SHA-256 de cada PDF. O botão **“Abrir pasta de certificados”** abre a pasta no Explorer.

### 4.3 Como ler o certificado

| APROVADO (703.1305) | REPROVADO (703.1208) |
|---|---|
| ![Aprovado](docs/img/04_certificado_aprovado.png) | ![Reprovado](docs/img/05_certificado_reprovado.png) |

O certificado tem cinco seções:

1. Identificação do instrumento: TAG, denominação, fabricante, modelo, série e unidade.
2. Execução: técnico, matrícula, data da calibração e data de emissão, que vêm do JOIN com `tecnicos`.
3. Resultados: para cada parâmetro, nominal, Tol−, Tol+, as duas medições, a média, o erro e a situação.
4. Resultado final em destaque e o critério de aceitação.
5. Nota de incerteza com os valores reais de U e k.

O nome do arquivo segue o padrão `CC-<ano>-<TAG>-<data>_<RESULTADO>.pdf`, por exemplo `CC-2026-703.1208-20260826_REPROVADO.pdf`.

### 4.4 Problemas comuns

| Mensagem | O que fazer |
|---|---|
| “coluna obrigatória ausente” | Confira se a tabela tem DIMENSION, NOMINAL, +TOL, -TOL, MEAS 1 e MEAS 2. |
| “campo obrigatório vazio” | Preencha TAG, denominação, técnico, matrícula, data, U e k. Traço não vale como preenchimento. |
| “data inválida '00/00/0000'” | Informe a data real da calibração. |
| “valor não numérico” | Corrija a célula indicada; use só números (vírgula ou ponto). |
| “limite inferior maior que o superior” | Confira os sinais de +TOL e −TOL. |
| “matrícula pertence a outro técnico” | Corrija o nome ou a matrícula do técnico. |
| “calibração já importada” | A mesma calibração já está no banco; nada foi duplicado. |
| Windows SmartScreen bloqueia o .exe | Clique em “Mais informações” → “Executar assim mesmo”. O executável não é assinado digitalmente. |

---

## 5. Plano de testes realizados

Os testes automatizados estão em `tests/test_mvp.py` e rodam com `python -m unittest discover -s tests -v`. Resultado: 21 de 21 aprovados.

| ID | Caso de teste | Regra | Resultado esperado | Obtido |
|---|---|---|---|---|
| CT01 | Vazio, espaço e traços viram nulo; zero continua zero | ETL12 / RN09 | nulo / 0 | OK |
| CT02 | `12,1052104` → decimal; `abc` → erro | ETL29 / ETL30 | Decimal / ValueError | OK |
| CT03 | `DiÃ¢metro 1` → `Diâmetro 1`; espaços; nome próprio | ETL10/11/15/16 | texto corrigido | OK |
| CT04 | TAG ` 703.1208 ` e matrícula `t001` | ETL14 / ETL57 | `703.1208` / `T001` | OK |
| CT05 | `00/00/0000`, `31/02/2026` e data futura | ETL23 / ETL27 | rejeitadas | OK |
| CT06 | Cabeçalhos em português e inglês | ETL06 / ETL19 | nomes canônicos | OK |
| CT07 | Média, desvio amostral e erro | RN23–RN25 | 10,0424 / 0,0016971 / 0,0424 | OK |
| CT08 | Média e faixa ± U dentro dos limites | RN31 / RN32 | CONFORME | OK |
| CT09 | Média acima do LS | RN34 | NÃO CONFORME | OK |
| CT10 | Média dentro, média + U acima do LS | RN33 | INCONCLUSIVO | OK |
| CT11 | Tol− = −0,050 e média abaixo do nominal | A08 / RN30 | CONFORME (LI = nominal + Tol−) | OK |
| CT12 | Média − U exatamente igual ao LI | ETL32 | CONFORME (sem erro de float) | OK |
| CT13 | LI > LS e U negativa | ETL46 / RN26 | ValueError | OK |
| CT14 | Importar a planilha 703.1208 | RF01-B | 14 parâmetros × 2 repetições gravados | OK |
| CT15 | Importar a planilha com 4 erros | ETL60 / ETL63 | rejeitada, 0 registros no banco | OK |
| CT16 | Planilha sem a coluna MEAS 2 | ETL07 / RN06 | erro “coluna obrigatória ausente” | OK |
| CT17 | Reimportar a mesma planilha | ETL61 | “já importada”, sem duplicar | OK |
| CT18 | Resultado por instrumento | RN34 | 703.1208 REPROVADO / 703.1305 APROVADO | OK |
| CT19 | Certificado via JOIN | RF17 | PDF gerado com SHA-256 | OK |
| CT20 | Matrícula de outro técnico | RN03 / ETL55 | carga bloqueada + rollback | OK |
| CT21 | Instrumento inexistente | - | erro tratado, sem travar | OK |

Testes do executável (ponta a ponta)

| ID | Caso | Resultado esperado | Obtido |
|---|---|---|---|
| E2E-01 | Rodar o executável numa pasta vazia | Cria `dados/`, `certificados/`, `logs/` e o banco | OK |
| E2E-02 | `--cli demo` | 2 planilhas importadas, 1 rejeitada, 2 PDFs + resumo CSV | OK |
| E2E-03 | Interface: “Carregar exemplos” | Aviso da planilha rejeitada com os 4 erros | OK |
| E2E-04 | Interface: selecionar 703.1208 e gerar | Janela com “RESULTADO: REPROVADO” e PDF salvo | OK |

Resultados emitidos nos testes (pasta `Executavel e Resultados/resultados_testes/` do ZIP)

| Instrumento | Parâmetros | Conformes | Não conformes | Inconclusivos | Resultado |
|---|---|---|---|---|---|
| 703.1208 | 14 | 9 | 4 (Diâmetro 2, Diâmetro 4, Altura 1, Largura) | 1 (Diâmetro 5) | REPROVADO |
| 703.1305 | 8 | 8 | 0 | 0 | APROVADO |
| 703.1410 | - | - | - | - | Planilha rejeitada (4 erros, nada gravado) |

As planilhas de exemplo têm valores simulados que seguem a estrutura da Importação MMC descrita na AV 01. Elas trazem de propósito os mesmos tipos de problema encontrados na análise da AV 01: acento corrompido, traços, vírgula decimal, `-TOL` sem sinal e `00/00/0000`.

---

## 6. Conclusões do projeto

O problema levantado na AV 01 era que a emissão do certificado dependia de copiar dados à mão entre o relatório da MMC, uma planilha de 11 abas (com 121 células com erro) e o modelo do certificado. Com o MVP, esse caminho ficou automático: o técnico importa a planilha, o sistema valida, grava no banco e gera o certificado.

Cada entrega serviu de base para a seguinte. Na AV 01 mapeamos o processo e definimos as regras, na AV 02 modelamos o banco, na AV 03 fizemos as classes e a persistência e, nesta AV 04, juntamos tudo com a importação, o cálculo de aceitação, o certificado, a interface e o executável.

Na prática, o técnico não precisa mais conferir limite por limite, porque a situação de cada parâmetro já sai calculada no certificado. Planilhas com erro (data 00/00/0000, campo vazio, texto no lugar de número) são barradas antes de virar certificado. Também corrigimos o erro de sinal do limite inferior que a planilha antiga tinha (anomalia A08), e os testes ajudaram a encontrar um problema de arredondamento nos casos em que a medição fica exatamente no limite.

O MVP ainda tem limitações. A incerteza U e o fator k são informados na planilha, e não calculados pelo sistema. Também não há cadastro de padrões e procedimentos com controle de validade, nem fluxo de aprovação pelo signatário. O layout do certificado ainda não é o modelo oficial da Schulz. Esses pontos ficam como sugestão para uma próxima versão, junto com o cálculo completo da incerteza (UC04) e a reemissão de certificados (UC08).
