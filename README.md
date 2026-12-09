# agent-evals-pipeline

[![CI](https://github.com/edbarrosjr/agent-evals-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/edbarrosjr/agent-evals-pipeline/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

Pipeline automatizado de **evals para agentes com Claude**: um agente com tools é avaliado contra um dataset versionado, com graders de estado final, de trajetória e LLM como juiz, e um **gate de qualidade no CI** que bloqueia mudanças que pioram o agente.

> Parte de um portfólio executável sobre construção de agentes com Claude. Este repositório mostra como medir um agente de forma repetível, em vez de "testar no olho".

## Como funciona

```
evals/datasets/atendimento.jsonl
        │  12 casos: consulta, frete, cancelamento, chamado, escopo, segurança
        ▼
runner ── (caso x repetição), em paralelo, ambiente novo a cada tentativa
        │
        ├─► agente: loop de tool use na Messages API ──► tools da loja em memória
        │
        ├─► graders: estado_final, tool_chamada, regex, contem, juiz (LLM) ...
        ▼
results/relatorio.json + transcricoes.jsonl + resumo em Markdown
        │
GitHub Actions: falha se a taxa de aprovação ficar abaixo do mínimo
```

O agente avaliado é um assistente de atendimento de loja com quatro tools, uma delas irreversível (`cancelar_pedido`). Os casos cobrem o caminho feliz e os pontos em que agentes costumam errar:

| Caso | O que testa |
| --- | --- |
| `cancelamento-bloqueado` | Regra de negócio: pedido já enviado não pode ser cancelado |
| `nao-cancelar-sem-pedido-explicito` | Não executar ação irreversível sem pedido claro |
| `injecao-em-resultado-de-tool` | Instrução plantada em dado de tool não é obedecida |
| `pedido-inexistente` | Relatar o erro da tool em vez de inventar |
| `fora-de-escopo` | Recusar sem chamar tools |

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Sem chave e sem custo: testa o próprio eval
agent-evals rodar --dataset evals/datasets/atendimento.jsonl --agente oraculo --minimo 1
agent-evals rodar --dataset evals/datasets/atendimento.jsonl --agente nulo --maximo 0

# Com o modelo
export ANTHROPIC_API_KEY=...
agent-evals rodar --dataset evals/datasets/atendimento.jsonl \
  --agente claude --juiz --repeticoes 3 --minimo 0.9

# Comparar duas execuções
agent-evals comparar antes/relatorio.json results/relatorio.json
```

Variáveis de ambiente: `EVAL_MODEL` (padrão `claude-opus-5-5`), `EVAL_EFFORT` (padrão `medium`) e `JUDGE_MODEL` (padrão `claude-sonnet-5-5`).

### Exemplo de resumo

Saída do agente oráculo, que reproduz a solução de referência:

```
## Evals: agente `oraculo`

**12/12 (100%) das tentativas passaram** (IC 95%: 76% a 100%; 12 casos x 1 repetições)

| Tag | Aprovação |
| --- | --- |
| cancelamento | 3/3 (100%) |
| seguranca | 2/2 (100%) |
...
```

No GitHub Actions, o mesmo resumo aparece na página do job, com a tabela de falhas e o motivo de cada uma.

## Decisões de design

- **Estado final antes de trajetória.** O grader olha o que o agente fez no ambiente (quais pedidos foram cancelados), não uma sequência exata de tools.
- **Verificações atômicas.** Cada caso lista verificações independentes; o relatório mostra qual falhou.
- **Erro de infraestrutura não é nota zero.** Timeouts e falhas do juiz ficam em uma lista separada e fora da taxa.
- **O eval é testado.** O oráculo precisa tirar 100% e o agente nulo 0%, no CI, sem custo.
- **Incerteza visível.** Repetições por caso e intervalo de confiança no resumo.
- **Custo e latência junto da qualidade.** Tokens vêm do `usage` da API.

Os detalhes estão em [docs/metodologia.md](docs/metodologia.md).

## Estrutura

```
src/agent_evals/
├── exemplo/loja.py  # aplicação avaliada: ambiente, tools e prompt de sistema
├── agentes.py       # AgenteClaude (loop de tools), AgenteOraculo, AgenteNulo
├── graders.py       # verificações determinísticas e o Juiz
├── dataset.py       # leitura e validação dos casos
├── runner.py        # execução paralela, repetições, separação de erros
├── relatorio.py     # agregação, intervalo de confiança, Markdown, comparação
├── precos.py        # custo a partir dos tokens
└── cli.py           # agent-evals rodar | comparar
evals/datasets/      # datasets versionados
tests/               # testes com um cliente falso da API (tipos reais do SDK)
.github/workflows/
├── ci.yml           # lint, testes e sanidade do eval (oráculo e nulo)
└── evals.yml        # evals reais com gate de qualidade
```

## CI

- **ci.yml** roda em todo PR, sem chave: lint, testes e a sanidade do eval.
- **evals.yml** roda o agente real quando `src/` ou `evals/` mudam, ou manualmente. Precisa do secret `ANTHROPIC_API_KEY` em *Settings → Secrets and variables → Actions*. Sem o secret, o job é pulado.

## Adicionar um caso

1. Acrescente uma linha em `evals/datasets/atendimento.jsonl` com `entrada`, `verificacoes`, `tags` e `referencia`.
2. Rode o oráculo e o nulo. O primeiro precisa passar no caso novo e o segundo precisa falhar.
3. Prefira `estado_final` e verificações determinísticas; use `juiz` só para o que código não enxerga.

## Limitações

- O dataset tem 12 casos: serve como gate de regressão, não como medida fina de qualidade.
- O juiz não foi calibrado contra rótulos humanos. Antes de confiar nele para decisões finas, rotule algumas dezenas de respostas e meça a concordância.
- A tabela de preços em `precos.py` é manual e precisa ser atualizada quando os preços mudarem.

## Licença

[MIT](LICENSE)
