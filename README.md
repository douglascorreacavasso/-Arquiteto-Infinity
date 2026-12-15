# ∞ Arquiteto Infinity — v0.16.0 (MVP experimental)

Orquestrador conversacional local independente para Windows, com interface Infinity Glass, Python, SQLite e pywebview. Integra GPT, Gemini e Ollama sem Codex obrigatório.

## Instalação Windows
O instalador oficial é `ArquitetoInfinity-Setup.exe` na raiz do repositório, publicado pelo workflow Windows somente após compilação e testes. Quando disponível, baixe e execute: assistente em português, instalação por usuário, menu Iniciar, atalho opcional na área de trabalho e desinstalação pelo Windows. Não exige Python instalado. Se WebView2 não estiver presente, o instalador usa o bootstrapper Microsoft (internet necessária). Ollama permanece separado e opcional.

Atualização: feche o aplicativo, baixe novamente o mesmo EXE e execute. O identificador fixo de instalação reutiliza a pasta anterior, atualiza os binários e preserva `%LOCALAPPDATA%/ArquitetoInfinity/`. Faça backup dos dados antes de atualizar. O instalador não migra automaticamente instalações manuais antigas feitas por BAT, mas usa o mesmo diretório de dados. Não é assinado digitalmente; confira a origem e o SHA-256 antes de instalar. Windows 10/11 x64. Os BAT são ferramentas de desenvolvimento, não o fluxo recomendado para usuários.

Configure os modelos e chaves na interface ou pelas variáveis OPENAI_API_KEY, GEMINI_API_KEY, INFINITY_GPT_MODEL, INFINITY_GEMINI_MODEL, INFINITY_OLLAMA_MODEL. Não publique credenciais. Autorize acesso remoto por projeto apenas quando desejar transmitir dados aos provedores. Comece com um ciclo.

## Escopo atual
Três agentes base (planejador, especialista, revisor) e até oito especialistas adicionais por projeto, projetos separados, SQLite, sessões individuais locais com renovação por limiar de caracteres, memória coletiva resumida, auditoria de cada chamada, cooldown de 60 s após HTTP 429, roteamento HTTP entre provedores autorizados, pausa/retomada e exportação Markdown. O contador aceita contribuições textuais revisadas e não exatamente duplicadas; isso não comprova qualidade absoluta ou execução de código. Não controla conversas originais do ChatGPT nem usa assinatura Plus como API. Cotas remotas continuam aplicáveis. Ollama depende do hardware.

## Documentação e testes
- [Arquitetura](docs/arquitetura.md)
- [Documento mestre](docs/documento-mestre.md)
- [Testes](docs/testes.txt)
- [Histórico de versões](CHANGELOG.md)
- Execute `python -m unittest discover -s tests -v`.

## Limitações
MVP textual com exportação de documento HTML e pacote de evidências; equipes planejadas por IA, imagens, DOCX/PDF nativos, aprendizagem baseada em qualidade e generalização entre projetos, orçamento monetário, cálculo real de tokens e memória semântica ainda planejados. A meta de um milhão de ciclos não garante prazo nem custo. Integrações reais e compilação Windows ainda precisam de validação. Os testes automatizados usam provedores simulados. As imagens de conceito não são capturas reais.

Dados locais em `%LOCALAPPDATA%/ArquitetoInfinity/`. Não publique banco, logs privados ou chaves.

## Primeiro teste no Windows (v0.3)
1. Baixe o instalador EXE publicado na raiz. Se já possui dados, faça backup da pasta local antes de atualizar.
2. Execute o instalador e abra Arquiteto Infinity pelo menu Iniciar. Inicie Ollama separadamente e selecione um modelo instalado em Motores de IA.
3. Crie um projeto com meta 1 e equipe básica, sem autorização remota. Confirme três respostas e um ciclo aceito se o revisor aprovar.
4. Crie outro projeto de software com equipe automática ou manual. Confira os cinco agentes; adicione um especialista pelo botão + Especialista antes de iniciar.
5. Confira as mensagens, auditoria, sessões e exportação Markdown. Feche e reabra para confirmar persistência. Só depois configure GPT/Gemini e autorize o envio remoto por projeto.

Equipe automática usa palavras-chave e perfis fixos, não um planejador LLM. Especialistas executam em sequência antes do revisor; não há paralelismo intraequipe. APIs reais e instalação Windows ainda requerem validação local.

## Retroalimentação corretiva (v0.4)
Configure de 0 a 5 retentativas automáticas por ciclo. A opção é persistente e vem desativada para projetos existentes e novos. Uma rejeição pode reabrir o mesmo número de ciclo, com motivo do parecer e trechos rejeitados para diagnóstico, sem incorporar essa saída à memória aprovada. O limite é por ciclo em cada execução iniciada; retomada manual concede novo limite. Erros técnicos e de provedor não são retentados por esse mecanismo. Pausar impede a próxima tentativa, mas não interrompe uma chamada já em andamento. Cada tentativa pode consumir novas chamadas e tokens.

## Orçamento e desempenho (v0.5)
Defina um teto acumulado de chamadas por projeto, incluindo reservas que falharam ou foram interrompidas. Zero mantém o comportamento anterior sem teto local. O sistema verifica e reserva atomicamente antes de cada envio; ao atingir o limite, bloqueia sem contar ciclo incompleto. Pause o projeto para alterar o teto. Ao retomar, a tentativa incompleta recomeça, sem apagar a auditoria. O teto não representa dinheiro, tokens nem cotas do provedor. O painel mostra respostas, falhas, interrupções e latência média por modelo; não representa qualidade de respostas.

## Pacote de entrega (v0.6)
Após pelo menos um ciclo aceito, use Gerar pacote de entrega na auditoria. O ZIP é gravado em `%LOCALAPPDATA%/ArquitetoInfinity/deliveries/`, com nome único, sem sobrescrever versões anteriores. Contém entrega.html (imprimível), ciclos.jsonl (mensagens dos ciclos aceitos) e manifesto.json (hashes, contagem e meta). Verifica sequência, contador e hash das contribuições antes de publicar. Saídas de IA são escapadas, não executadas. Geração local não consome novas chamadas. Um pacote parcial não representa conclusão do objetivo. Hashes detectam inconsistências, não são assinatura digital. O relatório completo anterior continua incluindo falhas/rejeições.

## Configuração de motores e repositórios (0.7.0)
O campo GitHub opcional é armazenado por projeto e incluído na auditoria/entrega; não autoriza acesso automático ao código. O catálogo Ollama consulta `/api/tags` e `ollama list` no mesmo servidor local, aceita porta configurável e mostra erros separados. A seleção múltipla alterna modelos por papel e ciclo e registra o modelo efetivamente chamado, com fallback sujeito ao orçamento. Modelos selecionados e chaves são de sessão; não cole segredos em projetos, relatórios ou GitHub. Use https://platform.openai.com/api-keys e https://aistudio.google.com/apikey para criar chaves próprias. GitHub não é motor de IA e o aplicativo não utiliza token GitHub nesta versão. Para outra integração, crie token restrito em https://github.com/settings/personal-access-tokens/new. Não há garantia de detecção de modelos em servidores ou perfis distintos; confira OLLAMA_HOST e OLLAMA_MODELS.

## Aprendizado operacional inicial (0.8.0)
Em um projeto pausado, marque **Otimizar modelos Ollama do planejador**. A opção fica desligada por padrão. Com pelo menos dois modelos locais selecionados, o sistema calibra até obter três amostras por modelo (janela das últimas 20 chamadas respondidas ou falhas por modelo/papel/projeto). Prioriza maior taxa de resposta e, em empate, menor latência média. A cada quinto ciclo lógico após calibração, usa a ordem rotativa anterior para explorar. Registra candidatos, política e métricas para auditoria. Não altera o revisor ou especialista, não habilita API remota, não muda o orçamento e não executa chamadas adicionais somente para aprender. Não é treinamento dos pesos do LLM nem garantia de qualidade. Desmarque para restaurar a rotação. Dados e resultados de outros projetos não são usados.

## Configuração guiada de GPT e Gemini (0.9.0)
1. Abra Motores de IA. Para OpenAI, clique em Gerar chave OpenAI (https://platform.openai.com/api-keys), entre na sua conta e crie uma chave no projeto desejado. Copie a chave diretamente para o campo Chave OpenAI. A API tem faturamento próprio, separado do ChatGPT. Use os identificadores retornados pelo catálogo autenticado; o nome de um modelo do ChatGPT não garante um identificador de API.
2. Para Gemini, clique em Gerar chave Gemini (https://aistudio.google.com/apikey), entre com a conta Google, crie a chave do projeto e cole no campo Chave Gemini.
3. Clique em Consultar modelos GPT/Gemini da minha conta. O catálogo consultado preenche sugestões no campo de modelo. Escolha o identificador e clique Aplicar. Listagem autenticada não garante acesso à inferência, saldo ou compatibilidade; teste com um projeto de meta 1 e autorização remota. Não compartilhe chaves por chat ou GitHub. Chaves permanecem somente em memória da sessão. As URLs de API já estão configuradas, não precisam ser digitadas.
4. Ollama: detecte modelos locais, selecione os desejados e aplique. Sem chave remota necessária para o servidor local.

## Arquivo de conversas (0.9.0)
Use Pesquisar arquivo de conversas para consultar mensagens históricas por agente, texto e estado, paginadas. A recuperação automática por palavras-chave é opcional, por projeto, limitada a três trechos de sessões arquivadas aceitas do mesmo agente (até mil mensagens candidatas); não é busca semântica. Não mistura projetos nem inclui rejeições na memória aprovada.

## Painel de operações e diagnóstico dos motores (0.10.0)
- Cartões por agente mostram o modelo efetivamente chamado, estado e tempo decorrido. Uma resposta OK indica retorno textual, não aprovação do ciclo. Conversas podem ser selecionadas e copiadas individualmente, em conjunto ou pelo arquivo; o painel não é reconstruído enquanto houver seleção de texto nele. Desative Acompanhar novas para manter sua posição.
- Motores de IA: Detectar modelos locais apresenta parâmetros, quantização e tamanho em disco quando a API os fornece, além de classificação heurística de peso e finalidade. A seleção recomendada escolhe até dois modelos leves e um médio, excluindo embeddings e modelos de visão reconhecidos. A opção automática prioriza modelos leves para gestão e modelos adequados à análise; a política adaptativa do planejador, se ativada, continua podendo reordená-los. Nenhum modelo é baixado automaticamente. Modelos pesados podem ser escolhidos manualmente.
- Testar por modelo ou testar selecionados em sequência mede resposta e tokens/s do Ollama em prompt curto. Testar resposta GPT/Gemini faz uma chamada curta explícita (pode consumir cota). Pause todos os projetos antes de diagnosticar. Testes não contam como ciclos de projeto. Resultados e configuração de motores são de sessão; não são benchmarks de qualidade ou medição de VRAM. Identificador Gemini é o nome do modelo (consulte o catálogo autenticado), não Gemini API Key.
- Organizar equipe automaticamente complementa a equipe existente por classificação nativa do objetivo, preservando instruções e respeitando o limite atual de 11 agentes por projeto. A criação automática inicial continua disponível. Não há gerente a escolher manualmente. As chamadas da equipe continuam sequenciais, não 30 modelos carregados ao mesmo tempo. O vínculo GitHub é somente referência, não acesso ou edição de código.

## Rede interativa e conversa com a equipe (0.11.0)
A rede exibe os modelos selecionados, com cores determinísticas por provedor/modelo, posições arrastáveis salvas por projeto e partículas emitidas apenas quando novas respostas registradas chegam à interface. Não representa tokens em tempo real. Os cartões continuam mostrando a alocação real; clique em um agente pausado para escolher um modelo preferencial ou Automático. Preferências não ignoram consentimento, disponibilidade, visão ou orçamento.

Minha conversa com a equipe permite enviar novas orientações sem editar o objetivo original. Elas são persistidas e entram na próxima tentativa que ainda não começou. Zero ciclos adicionais aproveita a meta restante ou abre espaço para nova tentativa após conclusão. Em modo Até revisão favorável, indique um teto adicional positivo: a meta original é preservada e o sistema estende um ciclo por vez se o revisor ainda não confirmou atendimento textual, até o teto. Rejeições, erros técnicos, cotas e pausa podem interromper antes. Um teto atingido com pedido pendente não é resolução. O modo comum preserva a contagem exata solicitada. Enviar não inicia automaticamente um projeto pausado: use Iniciar / retomar.

Anexe PNG/JPEG/WebP de até 4 MB. O arquivo e hash ficam no banco local. Na próxima tentativa, o especialista recebe os bytes reais por adaptador de visão compatível; se não houver modelo elegível, o ciclo bloqueia sem contabilizar sucesso. Modelos remotos só recebem dados quando a autorização remota do projeto está ativa. As outras funções recebem a contribuição textual do especialista, não necessariamente a imagem. Até 3 imagens pendentes e 20 orientações pendentes; recuperação histórica limitada. Não há execução de código nem comprovação visual de correção externa.

Entrega para você exibe resposta do revisor, quando fornecida, ou último ciclo aceito e memória acumulada, diferenciando resultado parcial, meta de contagem e revisão pendente. O pacote de entrega inclui orientações e hashes, sem incorporar os arquivos de imagem privados. Não é uma síntese integral independente de todos os ciclos. Os testes de API usam fixtures; animação, arraste, clipboard e análise de imagens reais exigem teste local.

## Múltiplos modelos remotos e Claude (0.12.0)
Em Motores de IA, consulte o catálogo de cada provedor, escolha um identificador e use Adicionar modelo do campo à lista. Até 32 modelos por família GPT, Gemini e Claude; Ollama mantém sua seleção múltipla. Claude usa a API oficial Messages com chave ANTHROPIC_API_KEY ou chave da Claude Console inserida na tela (https://platform.claude.com/settings/keys). A conta gratuita de chat não equivale a crédito API. Há uma credencial por provedor nesta versão, sem alternância automática de contas gratuitas para contornar cotas. Chaves ficam em memória da sessão. Todos os modelos entram na rede; o roteamento alterna candidatos por ciclo e respeita preferência, autorização remota e orçamento.
Contexto excedido: arquiva a sessão local e tenta novamente uma vez sem o histórico opcional, preservando objetivo, tarefa, plano e anexos. Cota/rate limit: suspende o provedor inteiro (não tenta outro modelo da mesma conta), respeita Retry-After numérico ou mínimo de 60 s; créditos esgotados conhecidos, mínimo de 1 hora. O mesmo papel pode prosseguir em outro provedor autorizado. Resposta truncada não conta; tenta alternativa. Se todos falharem, o projeto bloqueia com auditoria e exige retomada manual. Não consulta saldo real, não garante recuperação de respostas parciais e o cooldown não persiste ao fechar o aplicativo. APIs reais ainda precisam de teste.

## Estabilidade local compartilhada (0.13.0)
BIM e Infinity usam a mesma trava cooperativa de geração Ollama por usuário, em LocalAppData/InfinityBIM/ollama-generation.lock (Linux: ~/.local/share). Chamadas de texto do Infinity, benchmarks e chamadas de conversa do Maestro/provedores BIM passam pela trava; espera máxima de 30 segundos, dentro do prazo da chamada. Retenção solicitada de dois minutos. Não mede VRAM, não descarrega modelos de terceiros e não abrange todos os motores do BIM. Se a requisição expirar, não se garante o cancelamento no Ollama; o Infinity não tenta outro modelo local imediatamente no mesmo papel. Respostas de envelopes inválidos são classificadas como falha recuperável e auditada; nunca como ciclo aceito. Outros provedores só são elegíveis mediante autorização do projeto. Testes com fixtures e processos reais para a trava; homologação de GPU/modelos reais pendente.

## Recuperação do revisor e exportação (0.14.0)
O parecer é validado antes de marcar a chamada como respondida. JSON inválido aciona os demais candidatos elegíveis e uma retentativa de formato limitada por papel, sem refazer planejamento ou contribuições já recebidas na tentativa. Nenhum parecer inválido é tratado como aprovação. Se todos falharem, o ciclo não avança. O relatório completo continua disponível inclusive para projetos bloqueados, e o pacote ZIP contém somente os ciclos aceitos. A interface exibe confirmação ou falha persistente, caminho de gravação, botões de abertura de pastas e cópia da auditoria ou relatório completo. Os caminhos ficam em %LOCALAPPDATA%/ArquitetoInfinity/exports e /deliveries. A abertura de pastas e clipboard precisam de validação visual Windows.

## Preferências locais dos motores (0.15.0)
Em Motores de IA, marque Lembrar seleção e endereço dos motores neste computador e aplique. Somente endereço Ollama, identificadores selecionados e roteamento automático são salvos no SQLite local. Chaves continuam em memória ou variáveis de ambiente; não são gravadas, e campos de senha são limpos ao fechar o diálogo. Desmarcar e aplicar remove a configuração persistida. Alterar o endereço invalida o catálogo visível anterior; modelos selecionados precisam de nova conferência. O catálogo remoto não escolhe automaticamente um modelo dentre várias opções.

## Catálogo local verificável (0.16.0)
Modelos encontrados pela CLI também podem ser testados antes de aplicar. Cada modelo indica a fonte de descoberta (API/CLI); a lista distingue catálogo vazio de conexão indisponível e seleções não confirmadas. Pesquisa e filtros não alteram a seleção. Resultados de testes antigos são descartados na interface se o diálogo ou servidor mudar. A métrica tokens/s é exibida somente com contadores válidos. Um catálogo não comprova que um modelo esteja apto à inferência.
