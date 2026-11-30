# 01 – Estrutura do banco (AV 02)

O banco foi organizado em três entidades: **Técnico ou Solicitante**, **Equipamento** e **Medição**.

- **tecnico_solicitante:** guarda nome, matrícula, e-mail e setor de quem solicitou ou executou a calibração. Cada pessoa tem um identificador numérico, então os dados não se repetem em todas as medições.
- **equipamento:** guarda código (TAG), descrição, fabricante, modelo e número de série. O código é único, porque identifica o equipamento no processo.
- **medicao:** guarda o resultado de cada parâmetro: código e nome do parâmetro, valor nominal, tolerâncias, valor obtido, unidade, status e data.

## Relacionamentos

| Entidade | Relacionamento | Medição |
|---|---|---|
| Técnico ou Solicitante | 1 para N | Cada medição aponta para um responsável |
| Equipamento | 1 para N | O histórico fica ligado ao mesmo cadastro |

As chaves primárias identificam cada registro. As chaves estrangeiras mantêm os relacionamentos e impedem uma medição ligada a um cadastro inexistente. Com cadastros separados, uma correção de nome, e-mail ou modelo é feita num único registro, sem gerar versões diferentes da mesma pessoa ou do mesmo equipamento.
