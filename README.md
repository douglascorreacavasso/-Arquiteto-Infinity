# ∞ Arquiteto Infinity — v0.2.0 (MVP experimental)

Orquestrador conversacional local independente para Windows, com interface Infinity Glass, Python, SQLite e pywebview. Integra GPT, Gemini e Ollama sem Codex obrigatório.

## Instalação
Instale Python 3.11+ e Microsoft Edge WebView2 Runtime. Se desejar Ollama, inicie o serviço local na porta 11434 e baixe um modelo. Execute `INSTALAR_WINDOWS.bat` e, nas próximas sessões, `ABRIR_WINDOWS.bat`. Para gerar a distribuição, execute `GERAR_EXE_WINDOWS.bat` (pasta inteira dist/ArquitetoInfinity; não é instalador MSI assinado).

Configure os modelos e chaves na interface ou pelas variáveis OPENAI_API_KEY, GEMINI_API_KEY, INFINITY_GPT_MODEL, INFINITY_GEMINI_MODEL, INFINITY_OLLAMA_MODEL. Não publique credenciais. Autorize acesso remoto por projeto apenas quando desejar transmitir dados aos provedores. Comece com um ciclo.

## Escopo atual
Três agentes (planejador, especialista, revisor), projetos separados, SQLite, sessões individuais locais com renovação por limiar de caracteres, memória coletiva resumida, auditoria de cada chamada, cooldown de 60 s após HTTP 429, roteamento HTTP entre provedores autorizados, pausa/retomada e exportação Markdown. O contador aceita contribuições textuais revisadas e não exatamente duplicadas; isso não comprova qualidade absoluta ou execução de código. Não controla conversas originais do ChatGPT nem usa assinatura Plus como API. Cotas remotas continuam aplicáveis. Ollama depende do hardware.

## Documentação e testes
- [Arquitetura](docs/arquitetura.md)
- [Documento mestre](docs/documento-mestre.md)
- [Testes](docs/testes.txt)
- [Histórico de versões](CHANGELOG.md)
- Execute `python -m unittest discover -s tests -v`.

## Limitações
MVP textual; equipe dinâmica, imagens, documentos, aprendizagem adaptativa, orçamento avançado, cálculo real de tokens e memória semântica ainda planejados. A meta de um milhão de ciclos não garante prazo nem custo. Integrações reais e compilação Windows ainda precisam de validação. Os testes automatizados usam provedores simulados. As imagens de conceito não são capturas reais.

Dados locais em `%LOCALAPPDATA%/ArquitetoInfinity/`. Não publique banco, logs privados ou chaves.
