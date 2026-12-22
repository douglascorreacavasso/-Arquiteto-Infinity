# Arquiteto Infinity: aprendizado contextual de estratégia de projeto

Candidato opt-in somente para leitura. Serve para comparar qual modelo local
tem melhor histórico para o mesmo papel em primeira passagem, ou quando o
ciclo inclui feedback vinculado. A recomendação não é aplicada à fila,
não altera permissões e não executa, instala nem chama um modelo. O roteador
real, o backup, a versão, a main e o instalador não fazem parte da mudança.

O módulo usa as relações já persistidas pelo Infinity:
`projeto → tentativa → chamada` e `tentativa → feedback`.
Não cria grafo visual, não lê texto das orientações, não inclui imagens,
não exporta nomes de projetos e não cria registros de treino com conteúdo
privado. Para cada papel/contexto, aprende uma taxa de resposta útil
observada em ciclos validados; o contexto identifica a associação com
feedback, não sua eficácia ou a aceitação por parte da pessoa.

O baseline é o próprio `role_scores.rank_role`, que já combina qualidade,
aceitação e latência. A sugestão usa esse escore como referência para agregar
a amostra mais específica com até ±18 pontos de ajuste: mínimo quatro casos
e dois projetos distintos, exclui o projeto solicitado e usa apenas uma
chamada por modelo/tentativa. Sem observações suficientes, mantém a ordem
nativa. Exclusões nativas não são revertidas. A rota não é um teste de RAM,
de disponibilidade ou de permissões para execução.

## API

`GET /api/flow-learning-shadow?id=1&role=Especialista&context=com_feedback`

A mesma autenticação das outras rotas locais é exigida.
Valores de contexto: `com_feedback` e `sem_feedback`.
Papéis: `Planejador`, `Especialista`, `Revisor`.
A resposta informa baseline, sugestão, tamanho da amostra e `nao_aplicado:true`.

## Prova e limites

```bash
PYTHONPATH=. python -B tests/test_flow_learning.py
PYTHONPATH=. python -B -m unittest discover -s tests
```

O ensaio passa pelo `Engine.cycle` real e pelo servidor HTTP autenticado.
Doze projetos controlados alimentam 36 tentativas com 108 chamadas de
provedor **simulado**, incluindo os vínculos de feedback escritos pelo
fluxo real. O holdout usa quatro casos × dois contextos em bancos separados,
criados após obter o ranking, seguindo a hipótese de mudança de melhor
modelo no contexto de correção. Nessa fixture planejada, o baseline
com ranking global validou 4/8 e o candidato contextual 8/8.
Também foram verificadas a ausência de chamadas na consulta, manutenção
da fila, ausência de ajuste sem evidência, exclusão e token obrigatório.
O relatório JSON guarda os resultados exatos.

Isto prova o encadeamento funcional e uma resposta ao contexto desenhado;
não mede ganho entre modelos reais, não demonstra generalização ou causalidade
e não autoriza adotar o candidato como padrão. O próximo critério é ensaio
prospectivo com projetos independentes opt-in, revisão humana e comparação
de qualidade, custo e latência, sem reutilizar casos de treino.
