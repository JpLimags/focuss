# Focuss

Plataforma web de estudo para pessoas com TDAH: gera flashcards a partir do material do aluno,
agenda revisões com repetição espaçada (SM-2) e recompensa o esforço com XP, níveis e missões. Disciplina APS, IFCE Maracanaú.

## Estrutura
- `src/focuss/core/`: regras determinísticas (SM-2, gamificação). Sem LLM, 100% testáveis.
- `src/focuss/rag/`: extração de PDF, chunking, embeddings e geração de cartões.
- `src/focuss/dados/`: modelo do UML (SQLAlchemy) e conexão com o banco (SQLite; `FOCUSS_DB_URL` para trocar).
- `src/focuss/servicos/`: casos de uso (ex.: enviar documento). A camada web só chama esta camada.
- `src/focuss/api/`: camada web. `app.py` monta a aplicação, `rotas/` tem um arquivo por assunto.
- `tests/`: testes automatizados. `docs/`: requisitos, UML e wireframes.

## Rodando
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
pytest && ruff check .
```

Subir a API (abre em http://127.0.0.1:8000/docs, onde dá para testar cada rota):
```bash
uvicorn focuss.api.app:criar_app --factory --reload
```
O banco fica em `data/focuss.db`. Em produção, defina `FOCUSS_SECRET_KEY`; sem ela, o login se perde a cada reinício do servidor.

### Com Docker (API + LLM local)
Sobe a API e o Ollama juntos, sem instalar Python nem Ollama na máquina (também funciona
com `podman compose`):
```bash
docker compose up -d --build                                    # só processador
docker compose -f compose.yaml -f compose.gpu.yaml up -d --build  # com placa NVIDIA
```
Abra http://localhost:8000. Na primeira vez, o serviço `modelo` baixa o `qwen3:8b`
(~5 GB) antes de a API subir (`docker compose logs -f modelo` mostra o andamento).
O banco e os índices ficam no volume `dados`; os modelos, no volume `modelos`.
O `.env` da raiz é lido se existir (`FOCUSS_SECRET_KEY`, SMTP, `FOCUSS_URL_BASE`).
Outro modelo: `FOCUSS_LLM_MODELO=llama3.1:8b docker compose up -d`. Outra porta:
`FOCUSS_PORTA=8080`.

Sem placa de vídeo o `qwen3:8b` leva minutos por geração; com uma RTX 4060 (8 GB),
de 10 a 15 segundos. A primeira geração depois de ligar demora uns 2 minutos, enquanto o
modelo carrega e aquece na placa. Para um servidor sem GPU, prefira um provedor externo
(veja abaixo).
Não rode o Ollama do computador e o do container ao mesmo tempo: os dois disputam a
memória da placa e tudo fica lento. Também não monte a pasta `~/.ollama` do Windows no
container: o Ollama do Linux grava links que o do Windows não consegue ler.

### No ar, para usar pelo celular
App para Android: [baixar o APK](https://github.com/JpLimags/focuss/releases/latest/download/Focuss.apk) (Releases). Para publicar uma versão nova,
`gh release create vX.Y.Z Focuss.apk`: o nome do arquivo precisa ser sempre `Focuss.apk`.

Neste PC com um túnel https (`deploy/ligar.ps1`) ou na nuvem com o Modal: veja
[deploy/README.md](deploy/README.md).

## Gerador de cartões (LLM)
Copie `.env.exemplo` para `.env` e preencha `FOCUSS_LLM_URL`, `FOCUSS_LLM_MODELO` e
`FOCUSS_LLM_CHAVE`. Funciona com qualquer provedor no formato da OpenAI (Kimi/OpenRouter,
Gemini, Moonshot, Groq, Ollama). Sem essas variáveis, o resto do sistema funciona e a rota
de geração responde que o gerador não está configurado.
Com o `qwen3` no Ollama, use também `FOCUSS_LLM_RACIOCINIO=none`: o modelo deixa de
"pensar em voz alta" e responde cerca de 2x mais rápido.

O LLM só recebe trechos do material. Cada cartão devolvido passa por uma checagem
determinística (`rag/fidelidade.py`): se as palavras da resposta não estão no trecho de
origem, o cartão é descartado. Todo cartão gerado nasce rascunho e precisa ser aprovado.

## Recuperar senha
Em "Esqueci minha senha", o aluno recebe por e-mail um link que vale 30 minutos e só uma vez
(guardamos só o hash do token). Configure `FOCUSS_SMTP_*` e `FOCUSS_URL_BASE` no `.env`
(veja `.env.exemplo`). Sem SMTP, o e-mail com o link aparece no terminal do servidor.

## Trilha de conhecimento
Cada material vira uma trilha de etapas, na ordem do PDF (até 10 etapas). Em cada etapa o
aluno responde itens de verdade, corrigidos na hora: múltipla escolha, verdadeiro ou falso
e completar lacuna. Os itens são gerados pelo LLM só a partir dos trechos da etapa e passam
por checagens determinísticas (`rag/geracao_itens.py`); nascem rascunho e precisam ser
aprovados. Acertar 70% conclui a etapa e libera a próxima. XP só na primeira conclusão
(`core/trilha.py`). A revisão de flashcards (SM-2) continua igual; o XP é o mesmo.

## Rotas principais
| Tela | Rotas |
|---|---|
| Login | `POST /api/cadastro`, `POST /api/login`, `POST /api/logout`, `GET /api/eu` |
| Senha | `POST /api/senha/esqueci`, `POST /api/senha/redefinir` |
| Documentos | `POST /api/documentos` (upload), `GET /api/documentos`, `GET /api/documentos/{id}/busca?topico=`, `POST /api/documentos/{id}/gerar` |
| Rascunhos | `GET /api/cartoes?status=rascunho`, `POST /api/trechos/{id}/cartoes`, `PATCH /api/cartoes/{id}`, `POST /api/cartoes/{id}/aprovar`, `DELETE /api/cartoes/{id}` |
| Hoje | `GET /api/hoje` |
| Sessão | `POST /api/sessao/iniciar`, `POST /api/cartoes/{id}/responder`, `POST /api/sessao/pausar`, `POST /api/sessao/encerrar` |
| Conta | `PATCH /api/eu` (modo foco), `GET /api/eu/exclusao`, `POST /api/eu/excluir` (pede a senha) |
| Progresso | `GET /api/progresso` (nível, sequência, dominados, conquistas), `GET /api/missoes` |
| Trilha | `GET /api/trilha`, `POST /api/documentos/{id}/trilha`, `POST /api/etapas/{id}/gerar`, `GET /api/etapas/{id}/itens`, `POST /api/etapas/{id}/aprovar-todos`, `POST /api/itens/{id}/aprovar`, `DELETE /api/itens/{id}` |
| Etapa | `POST /api/etapas/{id}/iniciar`, `POST /api/tentativas/{id}/responder`, `POST /api/tentativas/{id}/finalizar` |

## Convenções (clean code)
Funções pequenas com um propósito, nomes claros, regra de negócio fora da camada web, teste para cada regra.
Commits direto na branch `dev`, com CI verde antes de cada push. A `main` recebe só versões estáveis (entregas das sprints, com tag `sprint-N`).
