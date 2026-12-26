# Decisões de projeto

Registro curto das escolhas que mudam o comportamento da ferramenta. Cada item diz o que foi decidido, por quê e o que se perde.

## 1. Sem dependências além da biblioteca padrão
**Decisão:** o pacote só usa a stdlib. **Por quê:** um harness que roda em CI precisa instalar em segundos e não pode quebrar por conflito de versões com o sistema avaliado. **Custo:** bootstrap em Python puro (ok para centenas de casos; para milhares valeria numpy).

## 2. Comparação pareada, não só médias
**Decisão:** `compare` alinha os casos por id e faz bootstrap da diferença por caso. **Por quê:** os dois sistemas respondem às mesmas perguntas, então a variação entre perguntas (grande) some da diferença; intervalos de médias independentes seriam bem mais largos e esconderiam ganhos reais. **Custo:** exige a mesma suíte nas duas execuções (casos sem par são ignorados).

## 3. Regra do portão com tolerância *e* significância
**Decisão:** uma métrica reprova se a queda média passa da tolerância **e** o IC95% da diferença fica inteiro abaixo de zero; reprova também uma queda maior que 3x a tolerância mesmo sem significância. **Por quê:** só significância reprovaria quedas minúsculas com amostras grandes; só tolerância reprovaria ruído com amostras pequenas. **Custo:** com menos de `min_pairs` casos não há veredito estatístico ("dados insuficientes"), só o corte da queda grande.

## 4. Métricas devolvem `None` quando não se aplicam
**Decisão:** uma métrica sem o dado esperado no caso devolve `None` e o caso sai do cálculo dela. **Por quê:** tratar "não se aplica" como 0 ou 1 distorce a média. **Custo:** `n` varia por métrica; o relatório mostra o `n` de cada uma.

## 5. Falha do sistema avaliado é resultado, não exceção
**Decisão:** exceção do sistema vira falha do caso (campo `error`) e entra na taxa de erro, que também é critério do portão. **Por quê:** uma suíte que aborta no primeiro erro não mede nada, e esconder o erro inflaria as métricas.

## 6. Ancoragem lexical é proxy, não verdade
**Decisão:** a métrica `grounded` mede sobreposição de palavras entre resposta e contexto. **Por quê:** é determinística, grátis e roda em CI. **Limite:** não detecta uma afirmação falsa feita só com palavras do contexto; para fidelidade de verdade use um juiz LLM como métrica registrada com `register`.

## 7. Latência e custo no mesmo relatório da qualidade
**Decisão:** toda execução guarda latência por caso (p50/p95), tokens e custo estimado. **Por quê:** trocar um modelo por outro mais preciso mas 30x mais lento é uma decisão de produto, e o portão pode barrar por latência (`--latency-factor`).
