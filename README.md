# agent-evals-pipeline

[![CI](https://github.com/edbarrosjr/agent-evals-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/edbarrosjr/agent-evals-pipeline/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

Pipeline automatizado de **evals para agentes com Claude**: datasets versionados, graders plugáveis, relatório legível e um **gate de qualidade no CI** que bloqueia mudanças que pioram o agente.

> Parte de um portfólio executável sobre construção de agentes com Claude. Este repositório mostra como medir um agente de forma repetível, em vez de "testar no olho".

## Status

🚧 **Em construção.** O pipeline roda ponta a ponta com graders determinísticos. LLM-as-judge e avaliação de trajetória (tool calls) estão no roadmap.

## Como funciona

```
evals/datasets/*.jsonl ──► runner ──► agente (Claude) ──► graders ──► relatório
                                                                         │
                                         GitHub Actions: falha se pass rate < threshold
```

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Sem custo: valida o pipeline com um agente falso
agent-evals run --dataset evals/datasets/smoke.jsonl --agent echo

# Com o Claude
export ANTHROPIC_API_KEY=...
agent-evals run --dataset evals/datasets/exemplo.jsonl --agent claude --threshold 0.8
```

O modelo padrão pode ser trocado com `EVAL_MODEL`.

## Estrutura

```
src/agent_evals/
├── dataset.py   # leitura e validação dos casos (JSONL)
├── graders.py   # exact_match, contains, regex (+ llm_judge em breve)
├── agents.py    # EchoAgent (dry run) e ClaudeAgent
├── runner.py    # executa e consolida o relatório
└── cli.py       # agent-evals run ...
evals/datasets/  # datasets versionados
docs/            # metodologia
.github/workflows/
├── ci.yml       # lint, testes e dry run
└── evals.yml    # evals reais com gate de qualidade
```

## CI

- **ci.yml** roda em todo PR: lint, testes e um dry run sem custo.
- **evals.yml** roda os evals reais quando `src/` ou `evals/` mudam (ou manualmente). Precisa do secret `ANTHROPIC_API_KEY` em *Settings → Secrets and variables → Actions*.

## Roadmap

- [ ] Grader LLM-as-judge com rubrica
- [ ] Avaliação de trajetória (quais tools o agente usou)
- [ ] Agente com tools (ex.: usando o `mcp-server-brasilapi`)
- [ ] Execução paralela e repetições por caso (pass@k)
- [ ] Comparação com a última execução da `main` (regressão)

## Licença

[MIT](LICENSE)
