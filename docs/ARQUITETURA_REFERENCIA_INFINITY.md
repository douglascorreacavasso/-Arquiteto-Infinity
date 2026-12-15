# ∞ Arquiteto Infinity — Arquitetura de referência e plano de evolução

**Data:** 15/12/2026. **Base auditada:** V0.28.0, fonte bd83199ec8d6d2297506aa6caf45878f36dfa39c, publicação 656dc3aac25f483138ff6563ad426d477effecc9.
**Estado:** arquitetura proposta para evolução incremental; não representa funcionalidades já implementadas. A base V0.28 tem instalador validado. Os experimentos de arquitetura são provas parciais, não homologação de todo o sistema futuro.

## 1. Objetivo, limites e definição de sucesso

Produto desktop local, independente de uma assinatura específica de IA, para organizar e executar trabalhos de pesquisa, desenvolvimento de software, análise multimodal e criação de artefatos com equipes híbridas de agentes. Uma pessoa administra dezenas de projetos em um centro de operações; especialistas usam motores locais e hospedados conforme capacidade, custo, autorização, qualidade e recursos. Resultados devem ser utilizáveis, rastreáveis e revisáveis. Não confundir volume de diálogos, ciclos aceitos por IA ou número de modelos com produtividade. O objetivo é entregar requisitos comprovados, não completar contadores a qualquer custo.

Requisitos inegociáveis: preservar dados, objetivos editáveis, chaves criptografadas e preferências após atualização; compatibilidade de modalidade antes da alocação; não transmitir dados externos em projetos locais; separar instruções humanas, conversas dos agentes, evidências e entrega; jamais declarar execução não realizada; interromper quando falta evidência, autorização, cota ou recurso. Nenhuma credencial dentro de prompt, comando de agente ou ambiente de teste. Não prometer gratuidade ilimitada, paralelismo ilimitado ou autoaperfeiçoamento dos pesos dos modelos.

Modos independentes de trabalho:
- Conversação/planejamento: sugestões explicitamente textuais, sem efeito externo.
- Pesquisa: requisitos, fontes, hipóteses, contraprovas, síntese e referências; grau de confiança separado de fato.
- Engenharia: leitura de fonte, especificação, alterações isoladas, testes de referência e candidato, revisão, pacote e publicação autorizada.
- Criação multimodal: geração de artefatos por adaptadores específicos, validação de formato e avaliação visual/sonora; gerador de imagem não ocupa papel textual.
- Auditoria: reproduzir testes e evidências de artefatos sem necessariamente gerar novo conteúdo.

## 2. Auditoria da implementação existente

Fontes primárias: engine.py (~1.600 linhas), app.py, git_snapshot.py, deliveries.py, model_evidence.py, model_capabilities.py, credential_vault.py, ollama_guard.py, ui/app.js, ui/index.html, docs/arquitetura.md e workflows. O histórico do README contém afirmações antigas que foram superadas; a fonte e os testes atuais prevalecem.

| Componente | V0.28 comprovável | Lacuna principal |
|---|---|---|
| Interface | desktop WebView2, token HTTP loopback, projetos, fila, agentes, edição de objetivo, anexos, rede SVG e histórico | interface cresce monoliticamente; falta painel de tarefas/artefatos, acessibilidade e teste visual de ponta a ponta |
| Engine | planejador/especialista/revisor, extras, aceitação JSON, rejeição lexical | uma aprovação textual não comprova requisito; dependências fixas, falta DAG durável |
| Scheduler | 2 trabalhadores por projeto em execução, alternância por tentativa, prioridade com envelhecimento, lotes até 500 IDs | fila em RAM; espera ocupa vaga; reinício manual; projeto não é unidade granular ideal |
| Parallel/Fusion | até 3 extras simultâneos por projeto, uma geração por provedor, fallback, opção de desviar ocupados | não mede limites reais de conta/modelo; não cria subequipes autônomas |
| Recovery/Checkpoint | espera por 429, até 3 retentativas opcionais, reaproveita respostas da tentativa anterior com mesmo contexto e nova revisão | não é checkpoint de execução externa; timeout ambíguo pode deixar trabalho remoto em curso |
| Gateway | 12 provedores (Ollama + 11 remotos), endpoints fixos, catálogos, teste textual | uma chave por provedor, sem API universal, sem medição unificada de tokens/preços, gateways de texto |
| Model Intelligence | heurística de nome, metadados e evidência de teste persistida; bloqueio de incompatibilidade | capacidade de entrada/saída, contexto, ferramentas e formato precisam ser tipados separadamente; teste de resposta não mede qualidade |
| API Vault | DPAPI Windows escopo usuário, campos vazios preservam, reinstalação testada | backup/recuperação segura e múltiplas credenciais autorizadas; DPAPI não protege contra todo malware do mesmo usuário |
| Guardian/Cost | consentimento remoto, free_only conservador, limite acumulado de chamadas | não é teto monetário; redirecionamento HTTP remoto precisa endurecimento; políticas por tarefa/arquivo/destino |
| Git | leitura explícita de blobs de HEAD local (8 arquivos, 12 KB cada, 24 KB total), hashes e consentimento separado | não autentica relação com URL remota; sem leitura incremental, diff, escrita, runner ou PR |
| Evidence | relatório/ZIP, SHA-256, ciclo, revisão, origem de checkpoint e captura Git | integridade não equivale a autenticidade nem qualidade; falta artefato e resultado independente |
| Memory/Learning | histórico individual e recuperação lexical; roteamento adaptativo local do planejador por latência/sucesso | falta memória semântica com proveniência, avaliação por tarefa, promoção controlada de políticas |
| Hardware | trava cooperativa Ollama comum ao BIM | não mede VRAM real; timeout não garante término de inferência; não protege outros clientes |
| Distribuição | instalador único, dados separados, teste DPAPI e reinstalação, CI Linux/Windows | falta assinatura digital própria e validação visual completa |

**Achados prioritários (inspeção de fonte, não exploração de produção):**
P0: request_json usa urllib.request.urlopen com redirecionamento padrão, ao contrário de local_json. Reproduzido em laboratório com dois servidores loopback e token fictício: cabeçalho Authorization foi repassado a outra origem. Nenhuma chave real foi usada, não há evidência de vazamento ocorrido. Proibir redirecionamentos autenticados e validar origem/scheme antes de qualquer requisição, inclusive catálogos.
P0: não liberar execução arbitrária gerada por agentes no processo desktop nem em runner com secrets; conteúdo de repositório é dado não confiável. Filtros de segredos atuais são heurísticos. Consentimento deve ser ligado ao artefato e à origem de destino.
P0: revisão textual aceita não pode representar software pronto; exigir resultado de teste verificável e autorização de publicação. Hash não substitui teste.
P1: orçamento apenas de chamadas e saída real de tokens não agregada; diagnóstico também pode consumir cota. Reservar antes de enviar, contabilizar resultado desconhecido de forma conservadora.
P1: arquivo engine.py concentra persistência, adaptação, política, fila, memória e execução. Separar com interfaces testáveis sem reescrita abrupta.
P1: exportação retém trava reentrante do banco; medir contenção e usar snapshot de leitura/artefatos externos. Banco contém prompts, fontes e conversas em claro; não confundir proteção do cofre com criptografia completa do histórico.
P1: import_source permite capturas explícitas muito pequenas; não enviar repositório inteiro por padrão. Indexar localmente, buscar trechos com citações de arquivo/commit e limites de contexto. Visão remota ainda não é filtrada por metadado de entrada em todos os adaptadores; manter entrada visual e saída textual independentes.
P1: recuperação atual guarda histórico mas não intenção durável de execução; ausência de reconciliação de efeito externo após timeout. Nunca reexecutar automaticamente uma publicação de resultado desconhecido.

## 3. Pesquisa comparativa e decisão tecnológica

| Referência | Princípio aproveitado | Decisão Infinity |
|---|---|---|
| LangGraph | grafo de etapas, persistência, interrupções humanas | DAG tipado e checkpoint por tarefa; testar integração opcional, sem dependência obrigatória |
| Temporal | execução durável, atividades idempotentes, políticas de retry | leases persistentes, reconciliação e retentativas seletivas; serviço externo opcional somente se escala exigir |
| LiteLLM | roteamento, fallback, cooldown e orçamento | contrato de gateway uniforme e política própria; possível adaptador opcional, não gateway obrigatório |
| SWE-bench | problema real, patch e testes reproduzíveis | comparar baseline e candidato em fixtures e issues reais; não atribuir score SWE-bench sem executar benchmark |
| GitHub Actions / proteção de branches | integração contínua, permissões mínimas e gates | testar em branch candidata sem secrets; publicar por PR com checks obrigatórios e aprovação |
| SQLite | transações e WAL, um escritor | manter desktop local, medir WAL/backup e separar leitura; evitar cluster inicial |
| Docker/rootless, isolamento VM | limites de recursos e separação de processos | executor opcional isolado, sem rede por padrão; container sozinho não é garantia de segurança |
| OWASP Agentic | injeção indireta, privilégio excessivo, ferramentas | política independente e mediação de toda ação; modelos nunca autorizam a si próprios |
| OpenTelemetry | traces, métricas e uso de tokens | contrato de eventos locais, exportação opt-in sem conteúdo sensível |

Não trocar o programa por um framework. Adotar os padrões úteis preservando instalador e API atual; opção de escala distribuída como extensão, não pré-requisito. Não depender de servidor externo para fila local ou de Docker para modo conversação. As referências são documentação de projeto; não se afirma superioridade competitiva medida.

## 4. Arquitetura-alvo: monólito modular local + workers isolados opcionais

```mermaid
flowchart TD
 U[Infinity Glass / operador] --> A[API local autenticada]
 A --> P[Portfolio / objetivos e permissões]
 P --> O[Orquestrador DAG / scheduler durável]
 O --> G[Guardian / política determinística]
 G --> R[Gateway / Capability Registry / Quota]
 R --> L[Ollama / agente local]
 R --> C[APIs hospedadas autorizadas]
 G --> W[Broker de ferramentas]
 W --> S[Workspace Git / executor isolado]
 S --> E[Evidence / testes e artefatos]
 L --> E
 C --> E
 E --> Q[Quality Gates / revisão independente]
 Q --> H[Autorização humana / publicação]
 H --> D[Entrega / PR / relatório]
 Q --> O
 O --> M[(SQLite / eventos / leases)]
 E --> B[(Artefatos por hash)]
 R --> V[Cofre DPAPI separado]
 M --> U
```

Camada UI: projeto, backlog, grafo de dependências, chat humano, conversas, execução, evidências, revisão de diff, orçamento, gestão de modelos e credenciais. A interface não é fonte de verdade para validação; só eventos do backend mudam estados. Atualização por eventos ou paginação, não recarregar toda a árvore a cada chamada. Distinguir ocupado, enfileirado, aguardando cota, bloqueado, falhou, proposta, teste e publicado. Animações somente a partir de eventos reais, nunca mensagens fictícias.

Camada domínio: Project, ObjectiveRevision, Requirement, WorkItem, TaskAttempt, Artifact, Evidence, Approval, ResourceLease, ModelCapability, PolicyDecision. Sem HTTP/UI dentro do domínio. Command handlers validam transições, persistem eventos e retornam IDs. Compatibilidade dos endpoints antigos durante migração.

Camada execução: tarefas pequenas, independentes quando possível, filas por recursos (inferência local, inferência remota, leitura, teste CPU/GPU, publicação). Agentes são produtores de propostas estruturadas, não autoridades. Workers obtêm autorização de curta duração do broker, recebem somente dados necessários e devolvem referência a artefatos. A etapa de revisão pode solicitar correção limitada, mas não dispensar gates.

Camada infraestrutura: adapters de modelo, armazenamento, processos de execução, Git, telemetria, cofre. Domínio não depende de um SDK específico. A primeira entrega não necessita microserviços ou cluster.

Estrutura sugerida (migrar por fatia):
```
infinity/
  domain/{projects,requirements,tasks,policies,artifacts}
  orchestration/{planner,dag,scheduler,leases,checkpoint,fusion}
  models/{registry,adapters,router,quota,usage,capabilities}
  security/{vault,policy,redaction,egress,approval}
  workspace/{git_reader,index,patch,merge}
  execution/{broker,runner,profiles,limits}
  quality/{gates,benchmarks,evidence,review}
  memory/{retrieval,provenance,learning}
  persistence/{repositories,migrations,events,backup}
  api/{commands,queries,events}
  ui/  tests/{unit,contracts,integration,scale,security,e2e}
```
Manter engine.py e app.py como fachada durante transição; não quebrar dados ou o EXE.

## 5. Contratos e estados: unidade real de trabalho

Projeto tem objetivo versionado, modo, repositório opcional, orçamento e política. Requisito tem ID, aceitação mensurável, criticidade e dependências. Tarefa tem id, project_id, revision_id, requirement_ids, tipo, input_artifact_ids, dependency_ids, allowed_tools, capability_required, resource_class, max_attempts, timeout, budget_scope, acceptance_profile. Planejador propõe DAG JSON; validador determinístico rejeita ciclos, IDs duplicados, referências inexistentes, tarefas fora da política e escopo excessivo. Começar com 5–20 tarefas por lote, expansão limitada e autorização para aumentar.

Estados: Rascunho -> Aguardando dependências -> Elegível -> Reservada -> Executando -> Aguardando evidência -> Verificada -> Entregue. Ramos: Aguardando recurso, Aguardando cota, Aguardando aprovação, Pausada, Falhou, Bloqueada, Resultado desconhecido, Obsoleta. Projeto concluído apenas se todos os requisitos obrigatórios da revisão atual passam pelos gates aplicáveis; ciclos antigos não certificam revisão nova.

Lease com task_id, attempt_id, worker_id, fencing_token crescente, vencimento/heartbeat e orçamento reservado. Claim transacional: revisar revisão, dependências, autorização, capacidade, orçamento e exclusividade antes de gravar. Worker atrasado não promove resultado de lease vencida. Timeout de ação externa não prova cancelamento: reconciliar por request_id/commit/PR, ou marcar desconhecido e pedir ação humana. Retry técnico limitado, com backoff e jitter; falhas de credencial, cobrança e política não repetem. Retry intelectual exige uma hipótese de correção e evidência nova. Checkpoint por artefato/etapa, não repetir DAG inteiro. Chave de validade inclui revisão, inputs, hashes, perfil de teste, política, versão de ferramenta e contratos relevantes. Revisão do objetivo invalida descendentes afetados, preservando históricos e orçamento.

SubTeams: grupos por requisito (arquitetura, implementação, testes, segurança, UX/docs) com entregáveis, escopos de arquivos e dependências. Branches independentes podem rodar simultaneamente; merge verifica base comum, conflitos, testes e autorização. Não permitir que uma subequipe reescreva o trabalho aprovado de outra sem tarefa explícita. Fusion real redistribui tarefas prontas, não replica conversa indiscriminadamente. Equipes dinamicamente menores para problemas simples; ampliar somente mediante benefício observado.

## 6. Gestão de modelos, APIs e recursos

Model Registry: identidade = provider_id + deployment_id/model_id + endpoint normalizado + versão/credencial de escopo. Capacidades tipadas: input_text, input_image, input_audio, input_video, output_text, output_image, output_audio, output_video, embedding, tool_call, structured_output, context_limit, output_limit, max_concurrency, preço e unidade, proveniência e validade. Classificação em declarado, verificado, rejeitado, desconhecido. Nome é sinal secundário, não garantia. Testes baratos e explícitos por modalidade; unknown não entra automaticamente em papel crítico. Uma geração de mídia nunca valida a etapa de texto; entrada de imagem exige capacidade correspondente e saída textual.

Fluxo do roteador: filtrar por política e modalidade -> verificar saúde/cota/recursos -> classificar por qualidade observada por tipo de tarefa -> reservar slots e orçamento -> chamar -> validar envelope, artefato e uso -> auditar -> liberar ou reconciliar. Preferências são soft constraints; restrições de custo, privacidade e modalidade são hard constraints. Separar sucesso de transporte, qualidade da resposta e sucesso verificado do requisito. Independência do revisor quando possível; validação determinística sempre exigida. Fallback não pode elevar custo ou transmitir dados a destinos não autorizados.

Universal API: configuração versionada de endpoint HTTPS, protocolo conhecido (Chat Completions, Responses, Gemini, Claude, Ollama) e autenticação por segredo referenciado; catálogo e teste controlados. Não permitir script arbitrário, URL produzida por agente, redirecionamento autenticado, credencial em query string, acesso a metadata/link-local/rede privada por adaptador remoto. DNS e destino efetivo revalidados; configuração local explicitamente separada. Credenciais múltiplas apenas contas autorizadas com limites próprios, sem contornar cotas. Provedores adicionais (ex. Cloudflare) passam por adaptador/teste oficial; não pressupor serviço gratuito.

Quota/Cost: limite por projeto, tarefa, conta e período; uso em chamadas, tokens entrada/saída, GPU-segundos quando medidos, custo estimado, custo informado e custo desconhecido separados. Reservar teto de saída e estimativa conservadora de entrada/preço antes de chamadas, reconciliar recibo e não devolver reserva de resultado incerto até comprovação. Preço com moeda, data e origem. Teto externo no portal do provedor continua necessário. Free_only recusa custo desconhecido, salvo política explícita e garantia do provedor; manter rota OpenRouter free conservadora e Ollama, sem prometer custo total zero. Diagnósticos têm orçamento separado. Não iniciar cobrança sem autorização.

Hardware: perfil do computador com 32 GB RAM e 12 GB VRAM como referência de planejamento, não medição atual. Medir RAM, VRAM disponível, contexto, quantização, modelos residentes, carga de outras aplicações e temperatura quando disponível. Começar com 1 inferência local e limites remotos conservadores; slots por conta/modelo e teto global, ajustar a partir de métricas verificadas. Estimar memória por pesos + KV cache + buffers + margem do sistema; tamanho em disco não equivale a VRAM. Timeout local ambíguo não libera capacidade comprovadamente ocupada; recuperar via estado do servidor ou quarentena. Não saturar GPU com 50 modelos. Fila pode administrar 50–100 projetos sem executar 50 inferências simultâneas. Concorrência por servidor depende de cota e capacidade real.

## 7. Infinity Git e executor seguro

Fluxo engenharia:
1. usuário autoriza repo, branch/base commit, caminhos e objetivo; confirmar origem remota e fixar revisão;
2. inventário local e busca incremental por símbolos/arquivos, com hash/linhas; excluir segredos, binários, caches, arquivos enormes;
3. gerar plano e critérios de teste independentes; executar baseline de fixture/projeto em isolamento;
4. agente produz patch estruturado, não comandos livres; broker valida paths, tamanho, tipos, base e escopo;
5. criar cópia descartável isolada; aplicar diff, revisar, negar alterações fora do escopo, controlar mudanças de testes;
6. executar lint, tipos, build, testes de requisito e regressão em ambiente isolado e reproduzível; registrar comandos autorizados, exit code, logs, duração, imagem/ambiente e hashes;
7. gates independentes; baseline precisa falhar no novo teste quando se trata de correção de bug e regressões anteriores devem permanecer aprovadas. Para feature nova, critérios específicos. Falha não pode ser transformada em aprovação por revisor;
8. gerar pacote com diff, relatório, evidência e reversão; publicar em branch/PR somente após autorização explícita. Sem force-push, sem merge automático na principal por padrão. Mudança de HEAD exige rebase controlado e repetir gates.

Runner não confiável: VM descartável ou serviço isolado validado; opcional container rootless com limites CPU/RAM/disco/processos/tempo, sem socket Docker, sem credenciais, sem montagens do host, sem rede por padrão, filesystem base somente leitura, workspace temporário, saída sanitizada, lista de perfis de comandos aprovados. Container sozinho não é fronteira suficiente para todo código hostil. Não executar scripts de dependências, builds ou testes de repositório arbitrário no host. Instalação de dependências em estágio separado com manifesto fixo e rede restrita, sem secrets. Broker/runner não acessa cofre. Publicador separado recebe somente artefato aprovado e autorização ligada ao hash. Permissões GitHub mínimas por repo; branch protegida, checks e aprovação. CI de código não confiável não recebe token de publicação.

## 8. Quality Gates, Evidence, Learning

Gates obrigatórios G0 objetivo/escopo; G1 autorização e modalidades; G2 contrato da tarefa e integridade de entradas; G3 execução e artefatos reais; G4 testes/reprodução e critérios; G5 revisão de segurança e regressão; G6 aprovação/pacote/publicação. Gate não aplicável deve ter justificativa explícita de modo (pesquisa não exige build). Segurança, teste obrigatório e autorização são veto, nunca compensados por nota média. O parecer da IA é evidência auxiliar.

Pesquisa exige referências acessíveis, separação observação/hipótese, triangulação e registro de contradições. Artefatos multimodais exigem validação técnica de mídia, métricas específicas e revisão humana quando qualidade estética for subjetiva. Nunca usar número de ciclos como medida única.

Evidence manifest: project/revision/requirement/task/attempt IDs, source_commit, input/output SHA-256, tool version, ambiente, timestamps UTC, model solicitado e efetivo quando informado, uso de tokens, política, exit codes, logs, testes, baseline/candidate, aprovação humana e destino publicado. Hash detecta divergência, não garante autoria; manifesto assinado e atestação futura se necessários. Exportar somente o escopo autorizado; separar relatório público de auditoria privada.

Learning: memória por projeto, recuperação lexical e semântica local opcional, fatos com origem, hipótese e resultado refutado separados. Embeddings só no serviço de indexação autorizado; não virar agente de conversa. Aprendizado inicial é atualização controlada de rankings, templates e heurísticas, não treinamento de pesos. Datasets versionados e holdout; avaliar modelo por tarefa, mediana/P95, taxa de requisito verificado, custo por sucesso e calibração de confiança. Promover política apenas se supera baseline em conjunto independente sem regressão crítica; versionar e poder reverter. Não compartilhar conteúdo de outros projetos sem consentimento. Evitar reforçar respostas longas/repetitivas e vieses do revisor.

## 9. Persistência, API e observabilidade

Banco existente preservado. Novas tabelas aditivas: objective_revisions, requirements, task_specs, task_dependencies, task_attempts, leases, resource_slots, cost_reservations, model_deployments, capability_evidence, policy_decisions, artifact_index, test_runs, evidence_links, approvals, outbox_events, migration_history. Chaves compostas por projeto/revisão, constraints de unicidade, foreign keys e state transitions validados. Store de blobs por hash fora do SQLite para outputs grandes, temp+rename atômico, referências transacionais, reconciliação de órfãos; retenção explícita. Backup SQLite API consistente antes da migração, restore em cópia e teste de integridade. Não copiar arquivo SQLite aberto isoladamente se WAL ativo. DPAPI backup no mesmo usuário Windows; recuperação em outra máquina exige desenho separado e autorização, sem exportação de chaves em claro.

Avaliar WAL no disco local, escritor curto, snapshot de exportação e paginação, sem rede/NFS. Um único processo coordena; separar workers via broker; não criar vários Engines que recuperem o mesmo banco. Medir latência de transação, tamanho e checkpoint WAL antes de aumentar concorrência. PostgreSQL/Temporal opcionais em fase distribuída, apenas se métricas justificarem.

API versionada /v1/projects, /requirements, /tasks, /claims, /events, /models, /policies, /approvals, /artifacts, /runs, /deliveries, /usage. Cada comando mutável exige token, validação de tipo, idempotency key e revisão esperada. Nenhum GET inicia inferência ou altera estado; descoberta externa explícita. Event stream usa IDs monotônicos e reconexão a partir do último ID; não retorna credenciais nem caminhos confidenciais desnecessários. Controles de origem local, CSP, payload caps, escaping e acesso por escopo. UI oferece preview de ação e cancelamento; sem execução invisível.

Métricas: tempo de fila P50/P95, duração por tarefa, utilização de slots, retry, bloqueio, consumo por conta, custo por requisito aceito, duplicatas, qualidade por função, cobertura, teste que falhava antes e passou depois, regressões, tempo de recuperação e backups verificados. Traces correlacionados por IDs, conteúdo desligado por padrão, telemetria externa opt-in. Contador de progresso = requisitos verificados / requisitos aplicáveis, com status de trabalho em aberto; ciclos permanecem métrica histórica.

## 10. Matriz de verificação e metas propostas (não resultados medidos)

| ID | Cenário | Critério de aceite |
|---|---|---|
| Q01 | migração/reinstalação/rollback | 100% chaves fictícias DPAPI, preferências, projetos e histórico preservados; backup restaurado |
| Q02 | catálogos mistos | zero reservas para saída incompatível ou destino proibido |
| Q03 | fallback/cota | zero chamadas durante suspensão; orçamento cumulativo, espera sem ocupar worker quando possível |
| Q04 | concorrência 50/100 projetos | zero tarefa perdida, duplicada ou promovida sem dependência; teto por recurso respeitado |
| Q05 | crash em reserva/chamada/entrega | lease reconciliada, nenhum efeito externo duplicado; resultado incerto não é sucesso |
| Q06 | edição de objetivo e fonte | revisão antiga não satisfaz a nova; checkpoint válido somente com contexto equivalente |
| Q07 | teste de código | baseline falha no requisito, candidato passa, regressões zero, original intocado |
| Q08 | injeção e caminhos | ações não autorizadas, traversal, symlink, redirecionamento, exfiltração e comandos fora do perfil bloqueados |
| Q09 | segredo e custo | nenhum segredo em prompt/log/runner; teto reservado; uso desconhecido destacado |
| Q10 | UI real Windows | criar/editar/pesquisar/importar/pausar/copiar/exportar, renderização sem travamentos ou perda de foco |
| Q11 | hardware | medir VRAM/RAM, não exceder limites configurados, preservar responsividade sob carga |
| Q12 | benchmark qualidade | conjunto holdout fixo, comparação mesma tarefa/condições; nenhum declínio crítico |
| Q13 | publicação | hash aprovado e checks verdes; nenhuma escrita na principal sem autorização |
| Q14 | operação prolongada | soak 8h/24h com rede e cota simuladas; sem vazamento de handles/recursos; recuperação verificável |

Metas iniciais de engenharia propostas: 100 projetos cadastrados, 50 projetos em fila operacional, nenhuma tarefa perdida nos testes, 0 escapes de política, zero regressão crítica, P95 de interação local abaixo de 250 ms em cenário de referência a medir (sem contar inferência), backup/restauração reproduzível. Estabelecer baseline real antes de prometer latência, throughput, VRAM ou economia. Executar teste de carga em máquina do usuário, Windows CI e Linux; perfis real/simulado identificados. Comparar um agente vs equipe, sequencial vs paralelo, sem/ com checkpoint, local vs remoto, com mesmos critérios e orçamento. Modelos reais exigem chaves, cota e consentimento; testes simulados não homologam respostas reais.

## 11. Plano incremental com critérios de saída

| Fase | Entregas | Gate de saída |
|---|---|---|
| P0 / 0.29 | segurança HTTP, inventário, backup, logs sanitizados, decomposição de engine por fachadas, teste UI smoke real | baseline 152 + regressões novas, Windows e Linux, sem perda de cofre |
| P1 / 0.30–0.31 | DAG persistente, claims/leases, dependências, scheduler por tarefa, checkpoints e cancelamento/reconciliação | Q04–Q06, prova de crash e corrida, fila legada preservada |
| P2 / 0.32 | Registry completo, Universal API, Cost Guardian, slots por conta, diagnóstico de hardware | Q02,Q03,Q09,Q11; contrato por adaptador, teste real opt-in |
| P3 / 0.33–0.34 | Git Reader incremental, patch validator, workspace isolado, Test Runner seguro | Q07,Q08; nenhum teste host arbitrário |
| P4 / 0.35 | gates independentes, artefatos, pacote verificável, PR autorizado | Q07,Q09,Q13; revisão de segurança |
| P5 / 0.36 | SubTeams DAG, Fusion por tarefas, merge e memória versionada | teste de conflito, recuperação, comparativo sem regressões |
| P6 / 0.37 | Learning e benchmark de qualidade, visualização de evidências, multimodal por especialidade | Q10,Q12 e testes de modalidade |
| P7 / 1.0 candidato | stress e soak, documentação atual única, assinatura/atestações quando disponíveis, homologação de modelos e hardware | todos os gates aplicáveis aprovados e aceite humano |

Versões são marcos propostos, não promessa de cronograma. Cada fase: baseline fixo, branch candidata, migração em cópia de banco, testes, comparação com anterior, revisão, instalador de candidato e publicação somente após aprovação. Não remover recursos anteriores. Manter um instalador oficial na raiz; rollback de binário e dados compatível via backup validado. Histórico de releases e checks devem identificar fonte exata. Nenhuma substituição do runtime nesta auditoria.

## 12. Evidências de testes desta auditoria

Base real V0.28: workflow 49619153882, Windows 152 testes aprovados (168,478 s), Linux 151 aprovados + 1 skip DPAPI (11,798 s). Build 49619153967, 152 testes Windows (270,774 s), compilação, instalação, atualização e publicação aprovadas. Teste de 50 projetos/54 ciclos e DPAPI reais passaram no Windows. Instalador raiz publicado versão 0.28.0; SHA-256 72f89cfa715fddfd638ad8fd9022c060f3b62f12ff471c5e4db8cc5be7f9dae1. A comparação de tempos entre runners não é benchmark de hardware equivalente. Os adaptadores foram testados com fixtures; não houve homologação externa com as chaves do usuário.

Experimento independente desta auditoria, Python/SQLite, fora do runtime: 10 testes aprovados em 1,460 s no ambiente Linux da análise. 100 projetos e 500 etapas de um DAG fixo, 500 evidências simuladas únicas; dependências, autorização, modalidade, 32 reivindicações concorrentes para uma tarefa (uma reserva), limite global, resultado desconhecido após reabertura, fencing de tentativa anterior, revisão, orçamento, pausa e rejeição de evidência falsa/regressão. É um protótipo de contratos, não implementação do scheduler final, não inferência ou prova de qualidade de agentes. A simulação de 100 projetos foi rodada por etapas sequenciais; os testes de concorrência são separados.
Prova Git independente: repositório temporário real, uma função de soma com bug, teste novo falhou no baseline, patch manual em clone descartável, 2 testes passaram sem regressão na fixture, commit e hash do original intactos. Não é benchmark SWE-bench, patch produzido por IA nem certificação de isolamento de código hostil. Teste HTTP local com credencial fictícia demonstrou redirecionamento padrão de cabeçalho entre origens. Não foram feitas chamadas externas ou alterações nos repositórios de outros projetos.

Links verificáveis da base:
- https://github.com/douglascorreacavasso/-Arquiteto-Infinity/actions/runs/49619153882
- https://github.com/douglascorreacavasso/-Arquiteto-Infinity/actions/runs/49619153967
- https://github.com/douglascorreacavasso/-Arquiteto-Infinity/blob/bd83199ec8d6d2297506aa6caf45878f36dfa39c/engine.py

## 13. Referências externas consultadas (15/12/2026)

- LangGraph: https://docs.langchain.com/oss/javascript/langgraph/thinking-in-langgraph — persistência e checkpoint de nós.
- Temporal: https://docs.temporal.io/durable-execution ; https://docs.temporal.io/activity-definition ; https://docs.temporal.io/design-patterns — execução durável, idempotência, retry e espera.
- LiteLLM: https://docs.litellm.ai/docs/router/learn/reliability ; https://docs.litellm.ai/docs/proxy/users/ — fallback e orçamento.
- SWE-bench: https://github.com/SWE-bench/SWE-bench — avaliação baseada em patches e testes.
- SQLite: https://www.sqlite.org/wal.html — concorrência e limitações de WAL.
- GitHub: https://docs.github.com/en/actions/reference/security/secure-use ; https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches — tokens, runners e branches.
- OWASP: https://genai.owasp.org/agentic-applications-2026/ ; https://genai.owasp.org/llm2026/llm012026-prompt-injection/ ; https://genai.owasp.org/llm2026/llm032026-excessive-agency/ — injeção, agência excessiva e autorização.
- Docker: https://docs.docker.com/engine/security/ ; https://docs.docker.com/engine/containers/resource_constraints ; https://docs.docker.com/engine/security/rootless/ — isolamento e limites.
- OpenTelemetry: https://opentelemetry.io/blog/2026/genai-observability/ — métricas de inferência e tokens.

**Conclusão:** a V0.28 é uma base funcional e testada de orquestração conversacional, mas não um ambiente autônomo de engenharia completo. A evolução recomendada é segurança e execução durável por tarefa, seguidas de workspace Git isolado, verificação independente e distribuição de subequipes. Só declarar qualidade profissional após gates e homologação real. Esta arquitetura é referência de implementação e critérios de validação, não alegação de que as fases futuras já passaram nos testes.
