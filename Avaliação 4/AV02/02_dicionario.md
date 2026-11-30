# 02 – Dicionário de dados (AV 02)

| Tabela | Campo | Tipo | Chave | Descrição |
|---|---|---|---|---|
| tecnico_solicitante | id_tecnico | INTEGER | PK | Identificador do responsável |
| tecnico_solicitante | nome | TEXT | | Nome completo |
| tecnico_solicitante | matricula | TEXT | UNIQUE | Matrícula da empresa |
| tecnico_solicitante | email | TEXT | | E-mail para contato |
| tecnico_solicitante | setor | TEXT | | Setor da pessoa |
| equipamento | id_equipamento | INTEGER | PK | Identificador do equipamento |
| equipamento | codigo | TEXT | UNIQUE | Código ou TAG |
| equipamento | descricao | TEXT | | Descrição do equipamento |
| equipamento | fabricante | TEXT | | Nome do fabricante |
| equipamento | modelo | TEXT | | Modelo do equipamento |
| equipamento | numero_serie | TEXT | | Número de série |
| medicao | id_medicao | INTEGER | PK | Identificador da medição |
| medicao | id_tecnico | INTEGER | FK | Responsável pela medição |
| medicao | id_equipamento | INTEGER | FK | Equipamento medido |
| medicao | codigo_parametro | TEXT | | Código do parâmetro |
| medicao | parametro | TEXT | | Nome do parâmetro |
| medicao | valor_nominal | REAL | | Valor previsto |
| medicao | tolerancia_inferior | REAL | | Menor valor aceito |
| medicao | tolerancia_superior | REAL | | Maior valor aceito |
| medicao | valor_obtido | REAL | | Valor encontrado |
| medicao | unidade | TEXT | | Unidade de medida |
| medicao | status | TEXT | | Conforme ou não conforme |
| medicao | data_medicao | TEXT | | Data AAAA-MM-DD |
