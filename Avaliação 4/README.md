# Projeto Aplicado I – Schulz S.A. | Automação da Emissão de Certificados de Calibração

MVP desenvolvido na UC **Projeto Aplicado I (UniSENAI)** com a empresa parceira **Schulz S.A.**

O sistema importa a planilha de Importação da MMC (`DIMENSION`, `NOMINAL`, `+TOL`, `-TOL`, `MEAS 1`, `MEAS 2`), higieniza e valida os dados e grava tudo num banco **SQLite**. Em seguida calcula a aceitação de cada parâmetro (**conforme / não conforme / inconclusivo**) e emite o **certificado de calibração em PDF**, com o resultado **APROVADO** ou **REPROVADO**.

**Linguagem:** Python 3 | **Banco:** SQLite | **Interface:** tkinter | **Executável:** PyInstaller (`Schulz_Calibracao.exe`)

**Equipe:** Nicolas Felippe da Rocha, Gustavo Sorato Favarin, Luiz Carlos Pinto, Joane de Paula Pontes Palmeira e Vinicius Kirchner Cardoso

## Entregas

| Entrega | Tema | Arquivos |
|---|---|---|
| AV 01 | Identificação do problema, requisitos, higienização e regras de negócio | `AV01/` |
| AV 02 | Modelagem e implementação do banco SQLite | `AV02/01_estrutura.md`, `AV02/02_dicionario.md`, `AV02/03_banco.sql` |
| AV 03 | MVP Parte 1: classes POO + persistência | `04_classes.py`, `05_main.py`, `06_mvp_parte1.md`, `AV03/` |
| AV 04 | MVP final: ETL + motor de certificados + interface + executável | `07_gerador_certificado.py`, `08_mvp_final_manual.md`, `build_exe.bat`, `tests/`, `exemplos/` |
| AV 05 | Pitch técnico-comercial (CalibraCert): slides, vídeo demonstrativo e ficha de entrega | `AV05/09_pitch_schulz.pdf`, `AV05/09_pitch_schulz.pptx`, `AV05/10_roteiro_pitch_video.md`, `AV05/roteiro_video.pdf` |

## Estrutura do repositório

```
├── AV01/                          # documento da AV 01
├── AV02/                          # estrutura, dicionário e script SQL da AV 02
├── AV03/                          # documento consolidado da AV 03
├── AV05/                          # pitch (slides), ficha de entrega e roteiro do vídeo da AV 05
├── 04_classes.py                  # AV 03 - classes de domínio e BancoDados
├── 05_main.py                     # AV 03 - demonstração no terminal
├── 06_mvp_parte1.md               # AV 03 - documentação
├── 07_gerador_certificado.py      # AV 04 - ETL + certificados + interface
├── 08_mvp_final_manual.md         # AV 04 - documentação final e manual do usuário
├── exemplos/                      # planilhas de Importação MMC para teste
├── tests/test_mvp.py              # 21 testes automatizados
├── build_exe.bat                  # gera o Schulz_Calibracao.exe no Windows
├── requirements.txt
└── docs/img/                      # imagens do manual
```

## Pitch e vídeo (AV 05)

- **Vídeo demonstrativo (YouTube, não listado):** https://youtu.be/8jH9H3iXC48
- **Slides do pitch:** [`AV05/09_pitch_schulz.pdf`](AV05/09_pitch_schulz.pdf) ([`.pptx`](AV05/09_pitch_schulz.pptx))
- **Ficha de entrega** (links, divisão de papéis e roteiro resumido): [`AV05/10_roteiro_pitch_video.md`](AV05/10_roteiro_pitch_video.md)
- **Roteiro completo do vídeo:** [`AV05/roteiro_video.pdf`](AV05/roteiro_video.pdf)

## Como executar

```bash
pip install -r requirements.txt
python 07_gerador_certificado.py                  # abre a interface
python 07_gerador_certificado.py --cli demo       # importa os exemplos e gera os certificados
python -m unittest discover -s tests -v           # roda os testes
```

## Como gerar o executável (Windows)

Dê dois cliques em `build_exe.bat`. O executável fica em `entrega_exe\Schulz_Calibracao.exe`. Os detalhes estão na seção 3 do [`08_mvp_final_manual.md`](08_mvp_final_manual.md).

## Regra metrológica (AV 01)

- Média das duas medições, comparada a **LS = nominal + Tol+** e **LI = nominal + Tol−**.
- **Conforme:** média + U ≤ LS e média − U ≥ LI.
- **Não conforme:** média fora dos limites.
- **Inconclusivo:** a faixa média ± U cruza um limite.
- O instrumento só é **APROVADO** quando todos os parâmetros são conformes.
