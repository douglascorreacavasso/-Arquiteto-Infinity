# Arquitetura de implementação v0.1

    UI Infinity Glass (webview local)
      -> HTTP loopback + token aleatório de sessão
      -> Engine / SQLite (projetos, agentes, tentativas, mensagens)
      -> fila: ThreadPoolExecutor (2 projetos)
          -> Planejador -> Especialista -> Revisor
          -> roteador (consentimento do projeto, configuração, fallback)
              -> Ollama / OpenAI / Gemini
          -> validação estruturada + SHA-256 + transação
              -> aceito: contador + resumo + próximo ciclo
              -> falha/rejeição: bloqueio e retomada manual
      -> exportação Markdown integral

As chamadas são independentes, com contexto montado pelo motor. Nenhuma sessão de navegador de provedor é automatizada. Todas as respostas bem-sucedidas são registradas individualmente. O revisor recebe o plano e o trabalho, e prefere um motor diferente do especialista quando permitido. A execução não confunde aceitação textual com teste de software. O motor não incrementa o contador em erro, rejeição ou duplicidade exata. A meta é por projeto, não global.

## Roadmap
1. Orquestração de grafos de tarefas, múltiplas equipes, comunicação tipada e dependências.
2. Limites de recursos, cooldown de API, orçamento máximo, estimativas com medições reais e controle de concorrência local.
3. Memória vetorial com referências de origem e compactação de contexto baseada em tokens; histórico e identidade por agente.
4. Ferramentas multimodais com artefatos reais, sandbox e permissões de gravação; testes determinísticos e consolidação final.
5. Infinity Learning Engine: métricas por tarefa/provedor, modelos de seleção com validação fora da amostra, política de exploração limitada e rollback. Não retreina GPT/Gemini; aprendizado de roteamento, não declaração de qualidade automática.
6. Stress tests com 50 projetos e 500 agentes simulados, depois carga real limitada, sem confundir simulação com execução de LLMs.

## Decisões de engenharia
Python/SQLite/pywebview foram escolhidos para prototipagem e execução local. O núcleo usa dependências padrão; a UI requer WebView2 no Windows. Não inclui credenciais, telemetria externa própria, autoexecução de código, nem publicação GitHub automática. O log é auditável localmente mas não inviolável; assinatura de evidências e backup verificado ficam para próxima fase. Exportar relatórios muito grandes exige futuramente streaming em vez de materializar em memória.

## Incremento v0.2.0 — continuidade e provedores
O banco migra aditivamente ao iniciar: agent_sessions e provider_calls preservam as tabelas anteriores. Uma sessão ativa por projeto/papel, com predecessor e histórico integral de chamadas novas (prompt, instruções, modelo, resultado, status e erro). A cada chamada, recupera até 12 respostas de ciclos aceitos, limitadas a 12.000 caracteres; renova a sessão quando as respostas acumuladas atingem 48.000 caracteres, levando um trecho de até 3.000 caracteres da última resposta aceita e a memória coletiva existente. Isso é heurístico, não contabilização de tokens nem resumo semântico validado. Sessões são locais, não conversas originais de plataformas. Respostas antigas de v0.1 continuam em messages, mas não são reconstruídas como chamadas históricas. Após HTTP 429 aplica cooldown de 60 segundos em memória e tenta outro provedor autorizado. Não garante que a cota tenha sido restaurada; se nenhum motor estiver disponível, bloqueia com motivo e exige retomada. Chamadas interrompidas são registradas na inicialização. A contagem de ciclos mantém a regra anterior. Sem alterações nos critérios de segurança ou consentimento remoto.

## Incremento v0.3 — composição de equipe
Os três papéis base continuam obrigatórios. Perfis determinísticos adicionam dois especialistas conforme escolha ou palavras-chave do objetivo. Até oito extras podem ser adicionados manualmente, com nomes únicos por projeto e instruções próprias. Cada extra tem sessão individual, recebe plano e contribuições precedentes; o revisor recebe a composição integral. A validação e o digest abrangem essa composição. Execução sequencial, sem criação dinâmica durante o ciclo, sem alteração de equipe enquanto o projeto está ativo. O esquema existente é reutilizado, preservando históricos. O planejamento por LLM, dependências DAG e paralelismo intraequipe permanecem futuros.

## v0.4.0 — Retroalimentação corretiva limitada
Rejeição textual ou duplicata pode desencadear nova tentativa do mesmo ciclo, até o limite explicitamente autorizado de 0 a 5 (por ciclo, por execução iniciada). A tentativa anterior fica auditada, e seu parecer e trechos são apresentados como dados de diagnóstico; não são promovidos à memória aprovada. Apenas aceitação incrementa done. Erro de provedor ou parecer inválido bloqueia; não há loop automático de falha técnica. Pausa é cooperativa na fronteira entre tentativas, não cancelamento de requisição em trânsito. A retomada manual reinicia o orçamento de retentativas. Controle de orçamento monetário, qualidade semântica e testes de artefatos continuam pendentes.

## Incremento v0.5 — orçamento e telemetria
Migração aditiva inclui call_limit (0–100.000.000, zero sem teto) e calls_reserved. Inicializa o contador com chamadas auditadas existentes (v0.2 em diante); trigger incrementa na mesma transação do INSERT de provider_calls. BEGIN IMMEDIATE protege verificação e reserva contra corrida. Uma reserva interrompida não é devolvida, pois não se pode garantir que o provedor não recebeu a requisição. Saltos de cooldown sem envio não consomem reserva. Não há débito monetário nem estimativa de tokens. Edição de teto bloqueada enquanto o projeto está ativo. Métricas agregadas por provedor/modelo e projeto são somente observacionais. O custo de agregação em históricos muito grandes ainda deverá ser medido e otimizado. Próximo passo: coleta de métricas de qualidade com evidências e política de roteamento adaptativo validada contra baseline.

## v0.6.0 — Pacotes de entrega
O módulo deliveries.py exporta snapshot de ciclos aceitos, em uma transação de leitura, com documento HTML escapado e sem JavaScript, JSONL de mensagens e manifesto de integridade. Recalcula o hash da contribuição combinada conforme o motor original, verifica sequência e contador, gera arquivos temporários e publica ZIP em caminho único. Arquivos anteriores permanecem intactos. A memória usada na exportação é proporcional ao conteúdo de um ciclo; a transação de leitura pode disputar recursos com gravações enquanto a exportação estiver ativa. O hash verifica consistência, não autenticidade ou correção semântica. Não há chamadas extras, geração de imagens ou execução de código de agentes. O botão é explícito e permite entrega parcial ou após a meta de contagem.

## Distribuição Windows
VERSION controla a versão de distribuição; mantenha-o sincronizado a cada nova versão. packaging/build.ps1 gera a aplicação PyInstaller e compila o instalador Inno Setup. AppId fixo e instalação por usuário em LocalAppData/Programs; dados, banco e entregas ficam separados em LocalAppData/ArquitetoInfinity. AppMutex impede atualização com aplicativo aberto. O setup não instala modelos Ollama nem exige Python prévio. O workflow Windows valida a reinstalação e desinstalação em ambiente de CI antes de gravar o único instalador na raiz. O autoteste verifica recursos estáticos, importação da camada WebView2 e API local, não renderização visual nem chamadas aos provedores. O instalador não possui assinatura digital própria.

## v0.8 — Infinity Learning Engine inicial
Política opt-in persistida em projects.adaptive_routing; routing_decisions guarda tentativa, candidatos ordenados e métricas observadas. Índice por projeto/papel/provedor/modelo/ID. Apenas a ordem dos candidatos Ollama no planejador muda. Janela de até 20 chamadas finalizadas (respondidas ou falhas); calibração de três por modelo, exploração pela ordem rotativa a cada quinto ciclo, demais escolhas por sucesso técnico e latência. Não há avaliação independente da qualidade da resposta, treinamento supervisionado ou promoção automática de políticas críticas. Não cruza dados de projetos. Um único modelo mantém o comportamento anterior. Sem chamadas extras. Desligar restaura baseline. A eficácia deve ser comparada em cargas reais antes de ampliar a outros papéis.

## v0.9 — arquivo e descoberta de modelos
history() consulta mensagens por projeto com paginação por ID e parâmetros SQL; arquivo inclui ciclos rejeitados apenas na visualização manual. archive_recall opt-in injeta até três trechos de até 850 caracteres de sessões fechadas aceitas do mesmo agente; busca lexical limitada às últimas mil candidatas. Não é índice semântico. discover_remote consulta GET /v1/models OpenAI e GET /v1beta/models Gemini com paginação e filtros, usando chave informada ou da sessão no cabeçalho. O catálogo não comprova compatibilidade ou saldo. Nenhuma chave própria fornecida; o usuário cria a sua em https://platform.openai.com/api-keys e https://aistudio.google.com/apikey. Modelo de referência gpt-6.2-sol, condicionado à disponibilidade. A interface possui links oficiais e consulta sob demanda.

## v0.10 — painel de operações
agent_activity recupera a última chamada auditada por papel; os cartões distinguem a tentativa atual das anteriores. Não simula atividade ou progresso. Perfis Ollama usam /api/tags (size e details) e heurísticas de nome para finalidade; benchmark explícito usa /api/generate com saída limitada e keep_alive=0. Resultados ficam em memória; tamanho em disco não é VRAM. O modo auto_local é opt-in e reordena candidatos já selecionados; exclui embeddings reconhecidos, prioriza pequenos no planejamento, limita preferência por pesados no restante. Teste remoto envia prompt fixo, valida resposta não vazia e associa resultado à configuração por fingerprint local da chave (nunca exposta). O diagnóstico tem exclusão mútua com a execução de projetos; não incrementa ciclos. Auto_team complementa perfis por regras determinísticas sem substituir instruções existentes. Cópia usa Clipboard API e fallback local; atualizações evitam destruir seleção ativa. Nenhuma alteração em critérios de ciclo ou consentimento remoto.
