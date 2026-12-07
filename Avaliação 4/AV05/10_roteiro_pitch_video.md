# 10_roteiro_pitch_video – Ficha de Entrega AV 05

**Unidade Curricular:** Projeto Aplicado I (UniSENAI) · **Docentes:** Prof. MSc. Hugo Menezes Barra e Prof. Rodrigo Losina
**Empresa parceira:** Schulz S.A. · **Solução:** CalibraCert – Emissão Automatizada de Certificados de Calibração
**Equipe:** Gustavo Sorato Favarin e Vinícios Kirchner Cardoso

## 1. Links da entrega

| Item | Link |
|---|---|
| Vídeo demonstrativo no YouTube (Não Listado) | [cole aqui o link do vídeo] |
| Repositório GitHub final (AV 01 a AV 05) | https://github.com/gustavofavarin/avaliacao-03-projetoaplicado |
| Apresentação do pitch | `09_pitch_schulz.pdf` (enviado no mesmo .ZIP) |

O link do vídeo foi testado em janela anônima do navegador e abre sem login: [ ] sim

## 2. Divisão de papéis na apresentação

| Integrante | Papel no vídeo | Slides |
|---|---|---|
| Gustavo Sorato Favarin | Abertura, problema da Schulz S.A., proposta de valor, ganhos, roadmap e encerramento | 01 a 05, 10 e 11 |
| Vinícios Kirchner Cardoso | Arquitetura técnica, estrutura do repositório e demonstração ao vivo do executável | 06 a 09 |

## 3. Roteiro resumido do pitch

1. **Abertura (Gustavo, ~0:30):** apresentação da equipe e da solução CalibraCert para a Schulz S.A.
2. **Problema (Gustavo, ~1:00):** o certificado depende do relatório da MMC, de uma planilha de 11 abas e de um modelo preenchido à mão. A AV 01 encontrou 121 células com erro, datas 00/00/0000 e uma fórmula de limite inferior que reprovava peças corretas.
3. **Solução e proposta de valor (Gustavo, ~1:00):** fluxo ponta a ponta Planilha bruta → Saneamento → Banco SQLite → Certificado PDF, num executável que abre com dois cliques.
4. **Arquitetura e repositório (Vinícios, ~1:30):** regras ETL da AV 01, banco normalizado da AV 02 (`tecnicos`, `equipamentos` e `medicoes`, com CHECK, UNIQUE e chaves estrangeiras), classes POO da AV 03 com herança e o build com PyInstaller da AV 04.
5. **Demonstração ao vivo (Vinícios, ~3:00):** abrir o `Schulz_Calibracao.exe`, importar a planilha com erros (recusada, nada gravado), importar as planilhas válidas, conferir o saneamento no SQLite e emitir um certificado APROVADO (703.1305) e um REPROVADO (703.1208).
6. **Ganhos e roadmap (Gustavo, ~1:00):** comparativo antes e depois, próximos passos (piloto, assinatura digital, integração ERP/MES e dashboard gerencial) e encerramento.

**Duração prevista:** cerca de 8 minutos (dentro da faixa de 5 a 10 minutos).

O roteiro completo do vídeo, com falas, cliques e consultas SQL, está em [`roteiro_video.pdf`](roteiro_video.pdf).

## 4. Conteúdo do arquivo .ZIP

- `09_pitch_schulz.pdf` (e `09_pitch_schulz.pptx`, opcional)
- `10_roteiro_pitch_video` (este documento)
