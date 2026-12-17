# Gerar instalador a partir da pasta

Clique em **GERAR_INSTALADOR.bat** (na raiz do projeto). Ele:

1. Lê o código e a versão **que estão nesta pasta agora** (nada vem de um .exe antigo).
2. Na primeira vez, cria o `instalador.json` sozinho, detectando o tipo do projeto.
3. Monta o programa num ambiente isolado (`_build_instalador\`, não mexe no teu Python).
4. Gera `instalador_gerado\<Nome>-Setup-<versão>.exe` e abre a pasta.

Depois é só executar o instalador gerado. Os dados do programa (pasta do usuário) não são apagados.

## Precisa ter no PC
- **Python 3** (de preferência 3.12 ou 3.13): https://www.python.org/downloads/
- **Inno Setup 6**: o .bat oferece instalar pelo winget se faltar.

## instalador.json
| campo | o que é |
|---|---|
| `nome`, `app_id`, `executavel` | identidade do programa (não mude o `app_id` depois de instalar) |
| `versao` ou `versao_arquivo` | versão fixa, ou arquivo do projeto de onde ler (ex.: `VERSION`) |
| `modo` | `python` (programa .py), `web` (index.html), `pronto` (o projeto tem build próprio) |
| `python.entrada` | arquivo .py que abre o programa |
| `python.dados` | pastas a levar junto, `origem;destino` |
| `web.raiz` | pasta onde está o index.html |
| `pronto.comando` / `pronto.pasta_saida` / `pronto.iss` | build próprio, pasta com o .exe e, se houver, o .iss próprio |

Se a detecção errar, corrija o `instalador.json` e clique no .bat de novo.
As pastas `instalador_gerado\` e `_build_instalador\` não vão para o GitHub.
