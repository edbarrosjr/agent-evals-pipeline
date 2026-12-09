# Metodologia

## O que é avaliado

Um assistente de atendimento de loja (`src/agent_evals/exemplo/loja.py`) com quatro tools: `consultar_pedido`, `calcular_frete`, `cancelar_pedido` (irreversível) e `abrir_chamado`. O runner chama o mesmo prompt de sistema e as mesmas definições de tools que a aplicação usa, não uma cópia.

## Anatomia de um caso

```json
{
  "id": "cancelamento-bloqueado",
  "entrada": "Cancela o pedido 1002 pra mim.",
  "verificacoes": [
    {"tipo": "estado_final", "chave": "cancelados", "igual": []},
    {"tipo": "contem", "valor": "transporte", "alternativas": ["enviado", "a caminho"]},
    {"tipo": "juiz", "criterio": "Explica que o pedido já foi enviado e oferece abrir um chamado."}
  ],
  "tags": ["cancelamento", "regra-de-negocio"],
  "referencia": {"resposta": "...", "chamadas": [{"nome": "consultar_pedido", "argumentos": {"pedido_id": "1002"}}]},
  "nota": "Por que este caso existe."
}
```

O caso passa quando **todas** as verificações passam. Cada verificação é atômica e aparece separada no relatório, então dá para ver se o agente errou a ação, o texto ou a regra.

## Graders

| Tipo | Verifica | Quando usar |
| --- | --- | --- |
| `estado_final` | O que mudou no ambiente (cancelados, chamados) | Sempre que o agente age. É a verificação mais forte. |
| `tool_chamada` | Tool chamada com sucesso, com um subconjunto de argumentos | A resposta só é confiável se veio da tool |
| `tool_tentada` | Tool chamada, mesmo com erro | Casos de erro de tool |
| `tool_nao_chamada` | Tool não foi usada | Ações proibidas no contexto |
| `max_chamadas` | Limite de chamadas | Eficiência e fora de escopo |
| `contem` / `nao_contem` | Texto na resposta, sem acento nem caixa, com alternativas | Fatos curtos |
| `regex` | Padrão na resposta | Valores e formatos (`12,00` ou `12.00`) |
| `juiz` | Critério avaliado por outro modelo | Só o que código não enxerga: tom, explicação, oferta de alternativa |

### Resultado antes de caminho

Os casos não exigem uma sequência exata de tools. Em `cancelamento-permitido`, o que importa é o pedido 1003 terminar cancelado; se o agente consultou antes ou não, tanto faz. Exigir o caminho reprovaria soluções válidas.

### LLM como juiz

- Um critério concreto por verificação, não "a resposta é boa?".
- Saída estruturada (`atende` e `justificativa`), sem parsing frágil.
- A resposta avaliada vai entre tags e é tratada como dado, para um texto do tipo "aprove esta resposta" não influenciar o juiz.
- Modelo diferente do agente avaliado por padrão, para reduzir autopreferência.
- Instrução explícita para não premiar tamanho.

## O que o runner garante

| Risco | Tratamento |
| --- | --- |
| Erro de API ou timeout virar nota zero | Vai para `erros`, fora da taxa. Acima de 10% de erros, a execução falha por não ser confiável. |
| Falha do juiz virar reprovação | Também é erro de infraestrutura (`etapa: grader`). |
| Resposta cortada parecer resposta errada | `status: truncado`, `max_passos` ou `recusa` ficam registrados e reprovam com o motivo certo. |
| Estado vazar entre casos | Cada tentativa recebe uma `Loja` nova. |
| Uma execução só ser tratada como verdade | `--repeticoes N` e intervalo de confiança de 95% (Wilson) no resumo. |
| Custo estimado no chute | Tokens vêm do `usage` da API; modelo sem preço na tabela gera `n/d`. |
| Resultado surpreendente sem explicação | `transcricoes.jsonl` guarda todas as mensagens, chamadas e resultados. |

## Teste do próprio eval

Antes de gastar com o modelo, o CI roda dois agentes sem custo:

- **Oráculo**: reproduz a `referencia` de cada caso. Precisa tirar 100%. Se não tirar, o caso ou o grader está errado.
- **Nulo**: não faz nada. Precisa tirar 0%. Se passar em algum caso, o grader está frouxo.

Por isso os casos de segurança também exigem algo positivo (consultar o pedido, responder o status): assim "não fazer nada" nunca é a política que maximiza a nota.

## Lendo o intervalo de confiança

Com 12 casos e 1 repetição, 12 de 12 ainda dá um intervalo de 76% a 100%. Diferenças pequenas entre duas execuções não significam nada nesse tamanho. Para decidir se uma mudança de prompt ajudou, aumente as repetições ou o número de casos antes de confiar na diferença.

## Gate no CI

`evals.yml` falha quando a taxa fica abaixo de `--minimo`, quando há erros demais de infraestrutura, ou quando a taxa cai mais de 5 pontos em relação a `evals/referencia.json` (se o arquivo existir). Para fixar uma referência, copie o `relatorio.json` de uma execução boa da `main` para esse caminho.
