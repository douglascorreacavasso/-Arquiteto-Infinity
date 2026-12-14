# ∞ Arquiteto Infinity
Documento mestre de produto e arquitetura / V0.2 — especificação de destino, não versão implementada.
Nome oficial corrigido; a implementação atual é o MVP v0.1.0, Python/SQLite/pywebview.

## 01 — Inteligência coletiva, continuidade e evolução verificável
Aplicativo Windows independente para organizar equipes persistentes de agentes conversacionais, com múltiplos provedores, produção multimodal, aprendizado operacional e ciclos auditáveis de melhoria. A experiência de continuidade “infinita” resulta do encadeamento de tarefas e conversas renováveis, não de recursos ilimitados.

### Escopo consolidado
- 50 projetos e 500 agentes como cenário de dimensionamento, não garantia de paralelismo remoto.
- GPT e Gemini por APIs oficiais, Ollama local para triagem, memória, organização e apoio proativo. Codex não é requisito.
- Equipes especializadas permanentes ou temporárias; comunicação cruzada, dependências e geração de documentos, imagens e outros arquivos.
- Execuções por objetivo, número exato de ciclos ou duração; evidências e checkpoints persistentes, consolidação final e retomada após interrupções.
- Aprendizagem de padrões de trabalho: selecionar modelos, equipes, prompts e estratégias mais eficazes, sem alterar autonomamente regras de segurança.

### Estado e decisões de projeto
Especificação inicial revisada. Propostas originais de tecnologia: Electron + React para interface, Python para serviço local e ferramentas, SQLite para estado e métricas. A implementação MVP utiliza pywebview; alternativas poderão ser avaliadas. Integrações usam APIs oficiais; não controlam automaticamente chats da interface original. Hardware de referência: 32 GB RAM e GPU de 12 GB, sujeito a medição.

## 02 — Arquitetura e provedores

    USUÁRIO / DASHBOARD WINDOWS
                 |
          API LOCAL + ORQUESTRADOR
                 |
          PLANEJADOR + FILAS + DAG
                 |
            ROTEADOR ADAPTATIVO
            /         |         \
          GPT       GEMINI     OLLAMA
            \         |         /
           AGENTES + FERRAMENTAS ISOLADAS
                 |
          VALIDAÇÃO + AUDITORIA
                 |
          MEMÓRIA + MÉTRICAS + APRENDIZADO
                 |_________________> ROTEADOR

| Camada | Responsabilidade |
|---|---|
| Motor nativo | Estado, filas, cotas, contagem, dependências, permissões e checkpoints. |
| GPT / Gemini | Raciocínio, pesquisa assistida, revisão cruzada, arquitetura, análise multimodal conforme modelo. |
| Ollama | Triagem, resumos, classificação, embeddings, apoio à gestão. /api/chat e /api/embed. |
| Ferramentas | DOCX/PDF, imagens via API ou ComfyUI, Git, testes, arquivos e pesquisa autorizada. |
| Roteador | Escolhe provedor/modelo segundo capacidade, qualidade medida, latência, custo, contexto e privacidade. |

### Contrato comum dos provedores
Adapter: list_models(), capabilities(), estimate_tokens(), generate(messages, tools, budget), cancel(), health(). Retorno normalizado: response_id, model, output, tool_calls, usage, latency, finish_reason, error. Cada provedor tem fila, limites, timeout, backoff e circuit breaker próprios. Nenhuma troca de modelo pode ignorar permissões, capacidades ou orçamento.

OpenAI: Responses API e estado de conversa/compactação quando compatíveis. Gemini: API de interações ou geração com histórico gerenciado. Ollama: descoberta de modelos instalados, limitação de VRAM, carregamento sob demanda. Nova sessão não reinicia cotas; APIs remotas têm cobrança e limites próprios [1–5].

## 03 — Equipes, conversas e memória

### Identidade persistente e sessões descartáveis
Projeto → equipe → agente → sessões de conversa → mensagens. Agente possui identidade, papel, instruções versionadas, ferramentas permitidas, preferências de modelo e métricas. Uma sessão nova pode inclusive migrar para outro provedor, desde que o contexto portátil seja recomposto e que o usuário permita o envio dos dados.

| Memória | Conteúdo |
|---|---|
| M0 / ativa | Mensagens recentes, objetivo atual, ferramentas e resultados imediatos. |
| M1 / resumo | Resumo versionado, decisões, hipóteses, pendências e referências aos originais. |
| M2 / histórica | Mensagens integrais, artefatos, pesquisa textual e vetorial. |
| M3 / estrutural | Identidade, regras do projeto, critérios e configuração de equipe. |
| M4 / coletiva | Fatos aprovados, decisões compartilhadas, evidências e conflitos. |
| M5 / auditoria | Eventos, ciclos, versões, uso, hashes e resultados de teste. |

### Renovação e continuidade
Medir ocupação do contexto, reservar espaço de resposta e iniciar checkpoint em limiar configurável (ex.: 75%, a calibrar). Ollama propõe resumo; validações conferem decisões e referências obrigatórias. Criar sessão sucessora com identidade, objetivo, resumo, pendências e trechos recuperados. Arquivar a antiga somente após persistir a sucessora. A compactação nativa pode complementar, mas não substitui memória portátil.

### Comunicação por mensagens e dependências
Cada mensagem entre agentes tem remetente, destinatário, projeto, tarefa, tipo, referências, versão e correlation_id. Uma fila de eventos aciona apenas destinatários relevantes; evita comunicação de todos com todos. Um grafo dirigido de tarefas (DAG) identifica dependências, bloqueios e artefatos obsoletos. A revisão pode reabrir uma nova versão de tarefa, sem criar ciclo inválido no grafo.

Exemplo: arquiteto GPT e crítico Gemini trabalham em avaliações independentes; documentador monta o rascunho; agente visual produz imagem; validador verifica versões, referências e requisitos antes da consolidação. O usuário vê uma aba por projeto e pode abrir agentes e históricos individuais.

## 04 — Ciclos verificáveis e execução longa

### Definição formal do ciclo
Um ciclo é uma unidade de trabalho configurada antes da execução: objetivo, tipo, versão de entrada, operação exigida, verificação, evidência e decisão. Ciclos de teste local, análise por IA e melhoria aplicada têm métricas separadas. Uma chamada ao modelo, um retry ou uma linha de log não equivale automaticamente a um ciclo completo.

    PLANEJADO -> RESERVADO -> EXECUTANDO -> VERIFICANDO
        -> EVIDENCIADO -> COMMIT ATÔMICO -> CONCLUÍDO
        -> FALHA / BLOQUEADO / CANCELADO (não contam)
        -> RETRY com o mesmo ID (nova tentativa, não novo ciclo)

O resultado pode ser melhoria aceita, rejeição fundamentada ou verificação sem mudança. Uma verificação válida sem ganho pode contar como ciclo de verificação, nunca como melhoria aplicada. Exigir evidências proporcionais ao tipo: teste executado, diff, resultado de ferramenta ou registro de avaliação. Persistir execução e contagem em transação única, com chave (run_id, cycle_no) única e registro separado das tentativas.

### Modo exato: 1.000.000 de ciclos
- Gerar IDs sequenciais por lotes; reservar tarefas com leases e heartbeat. Liberar dependências só após commit. Paralelizar somente ciclos independentes.
- Manter contadores distintos: planejados, tentados, concluídos válidos, falhos, melhorias aceitas e verificações sem mudança. Não declarar sucesso antes de N ciclos válidos e auditoria de lacunas.
- Checkpoints periódicos e após eventos críticos: cursor, fila, estado, referências, hashes. Na retomada, reconciliar tarefas pendentes e efeitos externos antes de repetir.
- Se quota, custo, falta de tarefas úteis ou erro persistente impedir progresso, pausar e explicar; usuário pode revisar o escopo. Não fabricar ciclos para atingir a meta.

### Limites físicos e planejamento
Exemplo matemático: 1.000.000 ciclos a 1 segundo por ciclo serial levariam 11,57 dias; a 10 ms, cerca de 2,78 horas. Para ciclos remotos, medir chamadas/ciclo, tokens, cotas e latência. Com 3 chamadas por ciclo, são 3 milhões de solicitações; a 100 por minuto, o mínimo teórico é 20,83 dias. Não prometer conclusão em horas sem benchmark. O modo por tempo entrega o que de fato completou.

## 05 — Aprendizado e retroalimentação

### Infinity Learning Engine (ILE)
Aprender a otimizar o trabalho, não presumir treinamento dos pesos dos modelos GPT/Gemini. A primeira versão coleta telemetria; depois aprende políticas de roteamento, seleção de agentes, padrões de erro, tamanho de contexto e priorização.

| Nível | Mecanismo |
|---|---|
| L0 / regras | Capacidades, permissão, orçamento, cotas, prioridade e heurísticas fixas. |
| L1 / estatística | Médias móveis, taxas de aceitação, latência, custo, regressões e retrabalho por tipo de tarefa. |
| L2 / padrões | Embeddings e agrupamento de falhas, busca de soluções anteriores, templates de prompts versionados. |
| L3 / decisão | Bandit contextual (ex.: Thompson sampling ou LinUCB) para escolher entre candidatos elegíveis; exploração limitada. |
| L4 / evolução | Avaliação offline, testes A/B, rollout controlado, reversão da política e aprovação para mudanças críticas. |

### Recompensa baseada em evidência
Proposta inicial: score = 0,45 qualidade validada + 0,20 aceitação + 0,15 cobertura de requisitos − 0,10 custo normalizado − 0,05 latência − 0,05 retrabalho. Pesos ajustáveis; tarefas críticas possuem aprovação e testes como condições eliminatórias. Não usar tamanho da resposta, concordância ou número de mensagens como prova de qualidade.

Características: tipo de tarefa, risco, modalidade, modelo e versão, tamanho de contexto, histórico de desempenho. Medir qualidade por testes, revisões independentes e feedback do usuário. Registrar política, candidatos, escolha, resultado e incerteza; não generalizar a partir de amostra insuficiente.

### Feedback proativo e combate a loops
A cada ciclo comparar estado anterior, requisitos, testes e novidade. Detectar duplicatas exatas por hash e aproximações por embeddings. Priorizar gaps de cobertura e falhas reproduzíveis. Se estagnar, replanejar, chamar outro modelo ou pausar. GPT e Gemini podem errar de forma correlacionada; discordância gera investigação e concordância não substitui evidência.

Não permitir que o mecanismo de aprendizado altere seus próprios critérios de auditoria, limites, permissões ou logs. Toda política tem versão, baseline e rollback. Treinamento local futuro de classificadores é opcional e depende de dados suficientes e autorizados.

## 06 — Código, dados e segurança
Estrutura futura (não confundir com os arquivos do MVP):

    infinity/
      desktop/          React + Electron ou webview, IPC restrito
      service/          API local, auth, bootstrap
      core/             projects, teams, agents, conversations
                        scheduler, cycles, feedback, validation
      providers/        openai, gemini, ollama, capability_registry
      learning/         telemetry, patterns, routing, evaluation
      tools/            documents, images, git, tests, sandbox
      storage/          migrations, repository, artifacts, backup
      tests/            unit, integration, recovery, load, security
      packaging/        Windows installer, icon, signed updates

### Modelo de dados essencial (SQLite)
projects(id, objective, rules); teams(id, project_id); agents(id, team_id, profile_version); sessions(id, agent_id, predecessor_id, provider); messages(id, session_id, payload_ref); tasks(id, run_id, status, input_version); dependencies(task_id, requires_id); runs(id, target_count, mode, budget); cycles(run_id, seq, state, evidence_ref); attempts(id, cycle_id, provider_request_id); artifacts(id, sha256, path, version); decisions(id, evidence_ref); events(id, seq, correlation_id); usage; policy_versions; learning_observations; checkpoints.

SQLite em WAL com um escritor coordenado, transações curtas, índices por projeto/run/status e paginação. Artefatos volumosos ficam em armazenamento local referenciado por hash. Logs append-only com encadeamento de hashes e backup externo opcional; adulterações tornam-se detectáveis sob o modelo de confiança adotado. Não prometer inviolabilidade absoluta.

### Segurança e isolamento
- Chaves OpenAI/Gemini no Windows Credential Manager/DPAPI; nunca em prompts, logs, arquivos de projeto ou GitHub. Acesso local autenticado; IPC com allowlist.
- Separar dados e permissões por projeto. Dados externos tratados como conteúdo não confiável. Bloquear instruções embutidas que tentem escalar acesso.
- Ferramentas em subprocessos isolados, diretórios permitidos, limites de CPU/RAM/tempo. Git push, publicação, exclusão e gastos acima do teto exigem autorização definida pelo usuário.
- Redigir segredos e dados sensíveis antes de chamadas remotas. Logs de uso, retenção e exclusão controláveis; backups verificados.

## 07 — Implementação e aceitação

| Fase | Entrega verificável |
|---|---|
| 1 / Base | Windows, projetos, agentes, equipes, SQLite, interface e logs reais. |
| 2 / Orquestração | Fila persistente, DAG, leases, ciclos idempotentes, pausa e retomada. |
| 3 / Provedores | Conectar Ollama, GPT e Gemini com testes de capacidade, cotas e orçamento. |
| 4 / Memória e ferramentas | Renovação de conversa, recuperação, documentos/imagens e rastreio de versões. |
| 5 / Feedback e qualidade | Revisão cruzada, testes reais, detecção de repetição e relatório final. |
| 6 / Aprendizado e escala | Telemetria, baseline, bandit controlado, benchmarks e instalador. |

### Testes de aceitação prioritários
- Criar 50 projetos e 500 agentes cadastrados sem perder isolamento; medir paralelismo real de acordo com recursos.
- Simular falha entre execução e commit, reiniciar e comprovar ausência de dupla contagem; executar meta exata com IDs completos e evidências.
- Forçar contexto longo e validar preservação de decisões, pendências e referências após renovação.
- Simular 429, indisponibilidade, esgotamento de orçamento e falta de VRAM; verificar pausas, recuperação e fallback autorizado.
- Comparar política adaptativa com baseline em tarefas reservadas; promover somente se qualidade não regredir e ganho for mensurável.

### Entrega e interface
Dashboard azul neon/vidro; abas por projeto; indicadores de ciclos válidos, custo, filas, gargalos e qualidade; auditoria por ciclo; histórico de agentes; exportação do resultado consolidado, relatório de ressalvas e manifesto de evidências. Publicação GitHub com index de download, ícone e instalador Windows; versões preservadas.

### Referências do documento original
1. https://developers.openai.com/api/docs/guides/conversation-state
2. https://developers.openai.com/api/docs/guides/compaction
3. https://developers.openai.com/api/docs/guides/rate-limits
4. https://ai.google.dev/gemini-api/docs/rate-limits
5. https://ai.google.dev/gemini-api/docs/text-generation
6. https://docs.ollama.com/api/chat e https://docs.ollama.com/api/embed

O documento é uma transposição textual do Word V0.2, com nome oficial corrigido e distinção entre arquitetura proposta e implementação atual.
