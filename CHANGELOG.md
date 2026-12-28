## 0.31.0 — Planejamento consultivo CAIN

- Estratégias benignas verificadas, DAG, agenda e memória separada; nenhuma chamada de modelo ou despacho.
- Shell Windows R2 aprovado preservado e ícone original fixado.

## 0.30.1 — 2026-12-16
- Trava de recursos (`resource_guard.py`): nenhum modelo local carrega — execução, pré-teste ou botão Testar — sem antes medir RAM e VRAM. Teto: 80% da RAM e 90% da VRAM do PC, descontando o que os outros programas usam. Modelo maior que o teto sai da escala com o motivo; modelo que não cabe naquele momento espera ou é trocado por um menor. Com memória apertada o modelo é descarregado logo após a resposta e o contexto cai para 4096. Nunca encerra processos de terceiros. Causa: pré-teste de 16/12 carregou llama3.1:70b (~40 GB) e travou o PC.
- Novo endpoint `GET /api/resources` (uso de RAM/VRAM e modelos que não cabem).
- Novos provedores hospedados: Kimi (Moonshot) e Mistral, compatíveis com OpenAI.
- Chaves continuam apenas no cofre do Windows em `%LOCALAPPDATA%\ArquitetoInfinity` (fora da pasta do programa e do Git); atualizações e reinstalações não as apagam.

## 0.30.0 — Gerente de modelos por papel e tela em abas
- **Gerente de modelos por papel** (`role_scores.py`): nota 0–100 por modelo **em cada papel**, aprendida com o histórico real do computador (respostas úteis, vazias, curtas, JSON inválido, timeouts, ciclos aceitos, tempo médio). Resposta vazia ou curta não conta mais como sucesso. Modelo com 3+ chamadas e menos de 1/3 de acertos num papel vai para o fim da fila daquele papel.
- **Pré-teste** dos modelos locais (análise em português e parecer em JSON, até 90 s cada), em segundo plano, compartilhando a mesma vaga do Ollama com os projetos.
- Roteamento local passa a usar a nota do papel (política `papel` registrada em cada decisão, com o motivo).
- **Tela em abas**: Ao vivo, Equipe e modelos, Conversa e entrega, Histórico, Ajustes. Painel ao vivo com números principais e uma raia por agente (modelo, tempo, barra, trecho da última resposta). Números detalhados recolhidos.
- Escala por papel com o motivo de cada escolha; lista de modelos com **Testar** e **Remover da escala**.
- Botão **?** com explicação em cada ajuste (retentativas, recuperação, paralelo, Fusion, modo gratuito, prioridade, limite).
- Sai o botão "Importar código Git local" da tela (função preservada no motor).
- Janela: barra de título escura no tom do app (cor da legenda no Windows 11), ícone ∞ na janela e na barra de tarefas também ao rodar pelo código, e transparência real da janela inteira.

## 0.29.2 — Timeout local não derruba mais o ciclo
- Um timeout do Ollama bloqueia só aquele modelo por 300 s; o provedor Ollama não entra mais em cooldown inteiro.
- O mesmo papel tenta mais um modelo local leve ou médio no mesmo ciclo; modelos pesados (> 9B) ou sem tamanho conhecido ficam fora dessa segunda tentativa. Limite: 2 timeouts locais por chamada.
- Corrige o travamento observado em uso real: projeto parado no ciclo 15 porque um timeout do `llama3.1:8b` como Especialista encerrava a tentativa, com `gemma3:4b` disponível e 100% de sucesso no histórico.
- Testes: comportamento antigo substituído; novo teste reproduz o caso real e falha na 0.29.1.

## 0.29.1 — Exclusão local e estabilidade em projetos antigos
- Exclusão transacional por confirmação de nome, somente com projeto inativo; identificadores monotônicos.
- Histórico prioriza motores Ollama confiáveis, penaliza falhas e evita recomeços imediatos após timeout.
- Diagnóstico de bloqueio no espaço de trabalho e espera visível no pré-diagnóstico.
- Atualização do manifesto e do instalador via pipeline existente, condicionado a testes.

# Histórico de versões

## 0.29.0 — segurança, backup e distribuição
- HTTPS limitado aos hosts oficiais e bloqueio de redirecionamentos remotos autenticados.
- Backup SQLite consistente, verificação de integridade, hash e botão de pasta local.
- Manifesto de versão/origem, documentação empacotada e validação de recursos estáticos e registro Windows no smoke test.

## 0.28.0 — Infinity Git somente leitura
- Importação explícita de arquivos textuais de HEAD local, com verificação do blob Git, SHA-256 e captura persistente por projeto/tentativa.
- Consentimento adicional para envio remoto, filtros básicos de segredos e tamanhos, sem execução ou escrita no repositório.
- Evidência nos prompts, relatório, ZIP e invalidação de checkpoints; seis testes com Git real e inferência simulada.
- Prazo específico do teste de 50 projetos Windows ampliado, sem remover asserções. Serialização de transações locais e diagnóstico de projetos incompletos após falha de conclusão na primeira repetição Windows.

## 0.27.0 — Infinity Fusion
- Roteamento flexível opcional por projeto: candidatos ocupados cedem a alternativas livres, com espera limitada e pausa cooperativa.
- Indicador de ocupação real, sem reservas enquanto aguarda, respeitando autorização, compatibilidade, cotas e modo gratuito.
- Oito testes adicionais de alocação, espera, suspensão, pausa, privacidade e persistência.

## 0.26.0 — Checkpoint e correção Windows
- Reaproveita respostas de tentativas com limite temporário quando o contexto permanece idêntico; sempre solicita nova revisão.
- Proveniência original, sem reservas artificiais de chamadas, sem partículas falsas, verificação no ZIP e histórico.
- Fecha conexões SQLite do módulo de evidências; amplia CI para Windows e Linux.
- Seis novos testes de checkpoint, invalidação, paralelismo, origem e fechamento de banco.

## 0.25.0 — Recuperação de limites temporários
- Retentativas técnicas opcionais (0–3 por ciclo), sem ocupar trabalhador durante cooldown e com retorno à fila justa.
- Preserva progresso, orçamento e autorização. Pausa e encerramento cancelam espera. Erros de cobrança explícita, credencial e modalidade não acionam recuperação por si sós.
- Sete novos testes de recuperação, alternativa funcional, limites, cancelamento, orçamento e reinício.

## 0.24.0 — Entrega rastreável por revisão
- Identifica respostas históricas após edição do objetivo; contagem de tentativas e chamadas por revisão.
- Evidência do último ciclo aceito: hash, modelos, estados e duração das chamadas, inclusive fallback.
- Relatório Markdown e manifesto ZIP distinguem revisões sem novas chamadas de IA. Quatro testes de regressão.

## 0.23.0 — Memória de compatibilidade
- Evidências de capacidade persistentes no SQLite, isoladas por servidor/credencial e modelo; cache positivo de sete dias e bloqueio por incompatibilidade confirmada.
- Teste Ollama no endpoint real de chat, validação de respostas remotas incompletas e detecção de mídia estruturada sem texto.
- Revalidação antes de reservar chamadas após espera da trava de provedor; fallback e reteste explícito sem perder credenciais.
- Sete regressões novas com fixtures, banco real e concorrência real de threads.

## 0.22.0 — Compatibilidade de modelos
- Classifica modelos por saída textual, visão com texto, geração de mídia, embeddings, ferramentas e capacidade desconhecida.
- Filtra catálogo, seleção em lote, rede, candidatos, preferências, preflight e reserva de chamadas. Unknown aliases exigem confirmação; OpenRouter solicita somente saída textual.
- Seis testes específicos com catálogos mistos e chamadas simuladas, incluindo zero reservas para modelos incompatíveis. Fixtures antigas receberam capacidades explícitas; teste da fila acompanha pausa antes de nova chamada.

## 0.21.0 — Fila justa de projetos
- Escalonador por tentativa, até dois projetos ativos simultaneamente, prioridade persistente e envelhecimento por alocações para evitar inanição.
- Pesquisa, posições de fila, central de seleção e início/pausa em lote; preserva limites e permissões de cada projeto.
- Pausa imediata para projetos aguardando, cooperativa após a tentativa para projetos em execução. Reinício seguro em estado pausado.
- Cinco testes adicionais, incluindo 50 projetos e 54 ciclos com fixtures e threads reais; nenhuma chamada a APIs externas.

## 0.20.0 — Catálogos e seleção em lote
- Integra correções pendentes de descoberta local: API/CLI, origem por modelo, distinção de catálogo vazio/indisponível e teste CLI-only.
- Busca e filtros locais; catálogo remoto pesquisável com seleção em lote em todos os 11 provedores remotos, limite de 32 modelos por provedor.
- Isolamento de respostas assíncronas e validação de métricas de benchmark. Preserva cofre, objetivos e paralelismo.

## 0.19.0 — Inferência hospedada e paralelismo
- NVIDIA NIM, SambaNova e Ollama Cloud (Chat Completions textual), catálogo, teste e configuração protegida.
- Paralelismo opcional de até três especialistas adicionais por projeto remoto; revisão aguarda o conjunto, rotação de candidatos por papel, exclusão de uma geração por provedor e orçamento transacional.
- Indicador de chamadas simultâneas e preservação dos relatórios e do cofre. Quatro novos testes de concorrência, integridade, limite e autorização; adaptadores cobertos pelo teste de contrato existente.

## 0.18.0 — Objetivo editável e controle de repetição
- Editor do texto original com revisão persistente, inclusive durante execução; histórico preservado e revisão vinculada a cada tentativa.
- Revisor orientado a exigir novidade e distinguir propostas de evidências. Rejeição conservadora de quase duplicatas longas na mesma revisão.
- HTTP 400 remoto suspende somente o modelo por cinco minutos, evitando repetição de chamadas inválidas. Relatório consistente com identificador do modelo e revisão.
- Cinco testes adicionais de edição, persistência, concorrência lógica, repetição e recuperação.

## 0.17.0 — Cofre persistente de credenciais
- Proteção DPAPI do Windows no banco local, gravação atômica junto às preferências, recuperação automática após reinício e atualização.
- Campos vazios preservam a chave existente; substituição e remoção seletivas, indicador salvo sem revelar segredo. Modelos lembrados por padrão.
- Sem armazenamento de chaves em texto puro em sistemas não suportados; falha de abertura preserva o cofre antigo.
- Testes de persistência, rollback, remoção, migração e instalação/reinstalação com chaves fictícias protegidas.

## 0.16.0 — Gateways e roteamento conservador
- Groq, OpenRouter, Kilo Gateway, Requesty e Z.AI (texto), configuração, teste e catálogo onde disponível.
- Rotação dos novos provedores por ciclo, fallback autorizado, suspensão de credencial HTTP 401 e tratamento de HTTP 402.
- Modo gratuito conservador por projeto: Ollama e rotas OpenRouter free; preferências antigas migradas sem chaves.
- Seis testes adicionais de contrato, privacidade, rotação, restrição de custo, credenciais e migração. APIs reais e UI Windows ainda não homologadas.

## 0.15.0 — Preferências e descoberta consistente
- Persistência opcional de modelos/endereço sem credenciais, remoção explícita e migração do banco.
- Invalidação do catálogo ao trocar servidor, contagem de seleção, limpeza de senhas do diálogo e escolha remota sem identificadores presumidos.

## 0.14.0 — Recuperação do revisor e exportação visível
- Validação do JSON de revisão antes de aceitar a chamada, fallback e retentativa de formato limitada; não inventa aprovação.
- Exportação atômica do relatório, mensagens persistentes de sucesso/falha, acesso às pastas e cópia da auditoria/relatório.
- Cinco regressões adicionais, incluindo 8 ciclos aceitos de 50 e falha no 9º, preservando exportação parcial.

## 0.13.0 — Estabilidade local compartilhada
- Trava cooperativa de geração Ollama compartilhada com o BIM desktop; prazo limitado e retenção de modelo de 2 minutos.
- Validação de envelopes malformados de Ollama/GPT/Gemini/Claude antes do fallback; rejeita truncamento. Em timeout local ambíguo ou fila ocupada, não dispara outro modelo local no mesmo papel.
- Sete regressões adicionais: respostas malformadas, recuperação, timeout, retenção e exclusão entre processos. Não é controle global de GPU.

## 0.12.0 — Catálogo ampliado e continuidade
- Claude API: catálogo paginado, teste, texto e imagem, integração com rede e preferências.
- Até 32 modelos remotos por provedor; seleção múltipla GPT/Gemini/Claude.
- Contexto excedido: nova sessão local e uma tentativa compacta; limitação/cota: suspensão do provedor e fallback autorizado; respostas truncadas não contam.
- Cinco testes adicionais com fixtures. Uma credencial por provedor; sem rotação de contas de chat gratuitas.

## 0.11.0 — Rede viva, orientações e resultado
- Rede dos modelos selecionados com cores por modelo, posição persistente e partículas de respostas registradas; preferência opcional por papel.
- Chat de orientações adicionais, imagem real em adaptadores de visão, isolamento e histórico sem sobrescrever o objetivo.
- Revisão com teto explícito e ampliação controlada de meta; resposta do revisor ao usuário e indicação de pendências no relatório e pacote.
- Oito novos testes de núcleo previstos; chamadas reais e validação visual Windows ainda pendentes.

## 0.10.0 — Central de operações e diagnóstico
- Layout mais compacto, cartões de atividade por agente e modelo real, duração e distinção entre configuração, resposta e validação.
- Seleção de texto estável, cópia por mensagem ou conjunto, acompanhamento opcional, arquivo de conversas preservado.
- Metadados Ollama, perfis heurísticos, seleção leve recomendada, roteamento automático por função e testes individuais/sequenciais com tokens/s.
- Testes explícitos de geração GPT/Gemini, validação de identificadores e composição automática complementar de equipes.
- Quatro novos testes de núcleo com fixtures; desempenho local, renderização e clipboard no Windows ainda precisam de validação de usuário.

## 0.9.0 — Configuração guiada e arquivo de conversas
- Catálogos GPT e Gemini autenticados sob demanda; seleção de identificadores e orientação de criação de chaves oficiais. Não há chave compartilhada nem validação de inferência por listagem.
- Busca histórica paginada por agente, texto e estado; recuperação lexical opcional de sessões arquivadas aceitas, com referências à mensagem/ciclo/sessão.
- Quatro testes adicionais com fixtures; sem chamada real às contas do usuário.

## 0.8.0 — Aprendizado operacional inicial
- Roteamento adaptativo opcional para modelos Ollama do planejador, com calibração, exploração periódica, ranking por taxa de resposta e latência, auditoria persistente e retorno à rotação original.
- Mantém a ordem dos provedores e modelos dos demais papéis; não modifica permissões ou orçamento.
- Três testes adicionais de ranking, isolamento e integração. Não mede qualidade intelectual nem treina pesos de modelos.

## v0.7.0
- Repositório GitHub opcional editável, catálogo de modelos locais com API e CLI, seleção múltipla com roteamento real, instruções e links oficiais de credenciais.

## Distribuição Windows — v0.6.0
- Instalador Inno Setup com identidade fixa, interface em português, atalhos, desinstalador, proteção contra atualização com aplicativo aberto e WebView2 sob demanda.
- Build Windows x64 via PyInstaller; fluxo automatizado publica somente após testes de núcleo, instalação, autoteste do EXE, reinstalação com preservação dos dados e desinstalação.
- Um único EXE público na raiz, substituído por builds validados. Sem assinatura Authenticode própria; dependência WebView2 obtida da Microsoft e verificada.

## 0.6.0 — Entregas locais verificáveis
- Exportação ZIP de documento HTML imprimível, evidências JSONL e manifesto SHA-256 dos arquivos.
- Snapshot consistente, conferência da sequência, contador e hash das contribuições aceitas; não exporta ciclos rejeitados como resultados.
- Texto escapado, versões únicas, escrita temporária e publicação por substituição atômica. Não consome chamadas adicionais.
- Cinco novos testes (27 previstos no total). Geração DOCX/PDF nativa, imagens e síntese semântica final continuam pendentes.

## 0.5.0 — Orçamento persistente e telemetria
- Teto acumulado de chamadas por projeto; zero desativa o teto. Reserva transacional e contador mantido por trigger SQLite.
- Bloqueio antes de novos envios ao atingir o teto, incluindo fallback, falhas e interrupções. Ciclo incompleto não conta.
- Métricas de reservas, respostas, falhas, interrupções e latência média por provedor/modelo.
- Interface para configurar orçamento e painel de desempenho. Quatro testes adicionais (22 casos previstos).
- Não estima custo monetário, tokens ou qualidade; ainda não altera automaticamente o roteamento com aprendizado de máquina.

## 0.4.0 — Retroalimentação corretiva
- Retentativas automáticas opcionais (0–5 por ciclo e execução), com configuração persistente e migração aditiva.
- Diagnóstico de rejeições com parecer e trechos anteriores, sem contaminar memória aprovada.
- Mesmo identificador lógico de ciclo até aceitação; erros técnicos interrompem; pausa impede novas tentativas.
- Quatro testes novos: recuperação, teto, erro de provedor e pausa concorrente. Total previsto: 18 testes com fixtures.

## 0.3.0 — Equipes configuráveis
- Perfis básico, software, pesquisa, criação e seleção automática por palavras-chave.
- Até oito especialistas adicionais por projeto; edição individual e execução sequencial antes do revisor.
- Revisão e hash incluem contribuições de toda a equipe; nenhum ciclo aceito se uma chamada obrigatória falhar.
- Três novos testes (14 casos no total). Equipes e sessões isoladas por projeto.
- Roteamento por papéis base mantido, sem mudanças destrutivas no banco.
- Guia de primeiro teste Windows. Não inclui executável compilado nem testes reais de modelos.

## 0.2.0 — Continuidade individual e resiliência
- Sessões locais persistentes por projeto/agente com predecessor e renovação heurística.
- Histórico recente de ciclos aceitos, memória coletiva e trecho de continuidade.
- Auditoria de chamadas bem-sucedidas, falhas e interrupções; prompts e respostas preservados localmente.
- Cooldown de 60 s para HTTP 429 e fallback entre motores autorizados.
- Interface exibe sessões, chamadas e espera do provedor.
- Quatro testes adicionados (11 casos no total). Não são testes reais das APIs.
- Limitações: três papéis fixos, sem equipes dinâmicas, sem geração multimodal, sem estimativa de tokens/cotas reais; sem reinício automático após cooldown se todos os motores bloquearem.

## 0.1.0 — MVP inicial
- Orquestração textual com três agentes, SQLite, UI local, três provedores e contador de ciclos aceitos.
- Sete testes de núcleo com fixtures, exportação Markdown, instalação por scripts Windows.
