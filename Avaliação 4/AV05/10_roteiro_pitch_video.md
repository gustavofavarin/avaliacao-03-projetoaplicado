# 10_roteiro_pitch_video – Ficha de Entrega AV 05

**Unidade Curricular:** Projeto Aplicado I (UniSENAI) · **Docentes:** Prof. MSc. Hugo Menezes Barra e Prof. Rodrigo Losina
**Empresa parceira:** Schulz S.A. · **Solução:** CalibraCert – Emissão Automatizada de Certificados de Calibração
**Equipe:** Gustavo Sorato Favarin e Vinícius Kirchner Cardoso

## 1. Links da entrega

| Item | Link |
|---|---|
| Vídeo demonstrativo no YouTube (Não Listado) | https://youtu.be/NuD34-oR_Ak |
| Repositório GitHub final (AV 01 a AV 05) | https://github.com/gustavofavarin/avaliacao-03-projetoaplicado |
| Apresentação do pitch | `09_pitch_schulz.pdf` (enviado no mesmo .ZIP) |

O link do vídeo foi testado em janela anônima do navegador e abre sem login: [x] sim

## 2. Divisão de papéis na apresentação

| Integrante | Papel no vídeo | Slides |
|---|---|---|
| Gustavo Sorato Favarin | Narração de todo o vídeo: abertura, problema da Schulz S.A., proposta de valor, arquitetura técnica, repositório, demonstração ao vivo, ganhos, roadmap e encerramento | 01 a 11 |
| Vinícius Kirchner Cardoso | Integrante da equipe (não narra o vídeo) | — |

O roteiro original (`roteiro_video.pdf`) previa falas do Vinícius nas partes técnicas; na gravação, todas as partes foram narradas pelo Gustavo.

## 3. Roteiro resumido do pitch

1. **Abertura (0:00):** apresentação da equipe e da solução CalibraCert para a Schulz S.A.
2. **Problema (0:22):** o certificado depende do relatório da MMC, de uma planilha de 11 abas e de um modelo preenchido à mão. A AV 01 encontrou 121 células com erro, datas 00/00/0000 e uma fórmula de limite inferior que reprovava peças corretas.
3. **Solução e proposta de valor (1:18):** fluxo ponta a ponta Planilha bruta → Saneamento → Banco SQLite → Certificado PDF, num executável que abre com dois cliques.
4. **Arquitetura e repositório (1:55):** regras ETL da AV 01, banco normalizado da AV 02 (`tecnicos`, `equipamentos` e `medicoes`, com CHECK, UNIQUE e chaves estrangeiras), classes POO da AV 03 com herança e o build com PyInstaller da AV 04.
5. **Demonstração ao vivo (3:14):** abrir o executável `Schulz_Calibracao`, importar a planilha com erros (recusada, nada gravado), importar as planilhas válidas, conferir o saneamento no SQLite e emitir um certificado APROVADO (703.1305) e um REPROVADO (703.1208).
6. **Ganhos e roadmap (5:53):** comparativo antes e depois, próximos passos (piloto, assinatura digital, integração ERP/MES e dashboard gerencial) e encerramento.

**Duração do vídeo:** 6 min 31 s (dentro da faixa de 5 a 10 minutos). Os tempos entre parênteses indicam onde cada parte começa no vídeo.

O roteiro completo do vídeo, com falas, cliques e consultas SQL, está em [`roteiro_video.pdf`](roteiro_video.pdf).

## 4. Conteúdo do arquivo .ZIP

- `09_pitch_schulz.pdf` (e `09_pitch_schulz.pptx`, opcional)
- `10_roteiro_pitch_video` (este documento)
