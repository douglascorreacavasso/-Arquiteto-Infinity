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
