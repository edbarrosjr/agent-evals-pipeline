# Metodologia

## Caso de avaliação

Cada linha de um dataset `.jsonl` é um caso:

```json
{"id": "capital-brasil", "input": "Qual é a capital do Brasil?", "expected": "Brasília", "grader": "contains", "tags": ["conhecimento"]}
```

## Graders

| Grader | Quando usar |
| --- | --- |
| `exact_match` | Resposta fechada e curta |
| `contains` | Resposta precisa mencionar um termo |
| `regex` | Formato (números, JSON, datas) |
| `llm_judge` (planejado) | Qualidade aberta, com rubrica |
| trajetória (planejado) | Verificar quais tools o agente chamou e em que ordem |

## Gate no CI

O workflow `evals.yml` falha quando o pass rate fica abaixo do `threshold`. O relatório vai para o resumo do job e para um artefato `eval-report`.
