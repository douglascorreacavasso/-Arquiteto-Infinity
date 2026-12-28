# Arquiteto Infinity 0.31.0 — Planejamento consultivo CAIN

## Escopo

Candidato isolado sobre main `baaa5b78ea3ce4e3c50bbbe7a462a7e748790a83` (0.30.1). Arquiteto Infinity é um orquestrador conversacional, não CAD. A aba Planejamento CAIN é consultiva: não inicia/cancela fila, não chama provedor, não executa código ou comandos, não altera objetivos, projetos, agentes, modelos, mensagens, tentativas ou grafo principal. Os três papéis reais (Planejador, Especialista, Revisor) e a quantidade de especialistas disponíveis no projeto dão limite ao modelo hipotético de agenda. Os valores de entrada são unidades estimadas sintéticas, não horas, tokens, dinheiro, latência de IA ou recomendação estrutural/engenharia civil. Os domínios são documentação de software, conceito civil não executivo e pesquisa/organização pacífica; sem execução ou construção real.

## Contrato e validação

`ui/cain-infinity-engine.js` compõe três alternativas: processo sequencial com revisão independente em duas etapas, exploração paralela com síntese, validação preliminar e aprofundamento. A semente seleciona pares complementares de tarefas de cada domínio. Cada DAG exige escopo, duas análises, síntese, revisão independente e verificação final, com variação explícita de profundidade. O caminho crítico determinístico escolhe ordem topológica por maior duração restante. CAIN R24 opcional usa contrato simbólico tipado de conclusão de dependências, com replay independente e fallback R22. Ambos usam o mesmo scheduler local, que atribui início/fim, respeita dependências, capacidade por papel, limite simultâneo, prazo e trabalho total. Propostas inviáveis abstêm. O oracle exaustivo independente enumera eventos/tarefas prontas para computar duração ótima. O recibo JSON `infinity.creative-strategy/1` contém tarefas, plano, agenda, prova, assinatura e hash; exporta somente após revalidação determinística. Nenhuma entrega foi de fato executada. A diversidade provém de estratégias e pares de tarefas definidos no domínio, não criatividade universal.

Bundle CAIN R24/R22 byte-pinado da integração Studio Games 0.4.3 (código 5dbd671), SHA256 `c54cf06603c864e7dbb878e14e7794f2ea9273d86d38981059ad5af43388820c`; sem pesos neurais, rede ou execução externa. `cain_feedback.py` armazena somente identificadores SHA256 e veredictos explícitos `useful`/`not_useful`, em arquivo local separado e limitado a 128 escopos × 24 assinaturas, com validação, lock e substituição atômica. Escopo é fingerprint de ID, revisão e perfil de papéis do projeto, sem nome, objetivo, texto, usuário ou credencial. Endpoints local `/api/cain-strategy-feedback` utilizam token já existente; não grava na leitura. Feedback somente prioriza opções recorrentes; não altera pesos nem projetos. Corrupção rejeitada sem sobrescrever.

## Holdout congelado

36 contextos sintéticos inéditos (3 domínios × 2 profundidades × 2 orçamentos × 3 seeds), 72 execuções de método, 216 estratégias tentadas. Mesmos DAGs e orçamento por estratégia; oracle exaustivo independente. SHA256 prova `50fb34b78aaed2b64330ce021fbed5e4a578745451e082fc39fdacc991597975`. Dados sintéticos em `CAIN_ESTRATEGIAS_HOLDOUT.json`; reproduzir com `node scripts/holdout-cain-estrategias.cjs <seed> <output.json>`.

| Orçamento de busca | Método | Feasíveis pelo oracle | Válidas e ótimas | Inválidas | Trabalho de busca | Agendamento | ms total |
|---:|---|---:|---:|---:|---:|---:|---:|
|64|Caminho crítico|27|19|0|2916|320|16,611|
|64|CAIN R24|27|19|0|3132|320|106,160|
|300|Caminho crítico|31|31|0|3222|546|13,350|
|300|CAIN R24|31|31|0|3924|546|41,768|

Mesma utilidade/agendamento e zero inválidas; baseline crítico ótimo em todos os retornos. CAIN não reduziu custo, nenhuma macro elegível. As diferenças de duração do planner local não são generalizáveis. Caminho crítico padrão; CAIN R24 permanece opção explicativa/simbólica, não alegação de ganho. A utilidade real do laboratório é comparar opções, esclarecer dependências e restrições antes do dispatch, não melhorar automaticamente a IA central.

## QA e compatibilidade

5/5 testes JS; 19/19 regressões Python 3.11 (memória, segurança, manifesto, backup, roles e grafo). Falha herdada reproduzida no grafo corrompido da base original byte-equivalente em Python 3.11/Windows (WinError 32 na limpeza da conexão SQLite aberta na inicialização). Correção única: fechar a conexão ao falhar e relançar exceção, sem alteração de esquema, pesos ou registros. Teste confirma arquivo inválido intacto e renomeável. QA real do servidor/Handler/UI em dois projetos sintéticos: três estratégias padrão e três R24, recibo, dois escopos de feedback, 403 sem token, 400 entrada inválida, abstenção, mesmos projetos/agentes/mensagens/tentativas, zero chamadas de provedores, fila vazia, zero JS errors. CSP preservada.

Shell Windows R2 previamente aprovado, `shell_window.py` SHA256 `8230277ab9875798ebb7a572cca9440afa8b8f0f659ee3bc9be1890c3657086e` (equivalência ao conteúdo incorporado no launcher 0.30.1), import explícito e mesma chamada `options()/attach()`. Ícone existente SHA256 `05e1f3f8ba797898f61dbc90c4f189180fdc87dcf2f86e9ec896c09b3750ac08` preservado na fonte e bloqueio de build se divergente. Manifesto existente `verify_assets` ampliado para os novos recursos e módulos; nenhum bypass. Branches de laboratório R461 e shell divergente não incorporadas. Não foi compilado nem instalado nesta etapa; requer gate de pacote/instalador nativo, backup de perfil SQLite/credenciais preservadas e teste pós-instalação.

Probe nativo inicial CI 52245148815 (artefato 18030395270): controles R2 e CSP real funcionaram (DOM/aria/header/drag binding/keyboard/frameless/round/hit-test/max/workarea/restore/min, criatividade e estado preservado). Única recusa: QA pediu largura 1100 em runner cuja janela ficou 1044×720. Ajustado somente o teste para solicitar tamanho dentro da área de trabalho/escala e medir antes/depois. Nenhuma mudança de shell, CSP ou geometria R2.
