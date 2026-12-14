# Histórico de versões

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
