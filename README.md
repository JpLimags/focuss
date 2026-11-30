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

## Gerador de cartões (LLM)
Copie `.env.exemplo` para `.env` e preencha `FOCUSS_LLM_URL`, `FOCUSS_LLM_MODELO` e
`FOCUSS_LLM_CHAVE`. Funciona com qualquer provedor no formato da OpenAI (Kimi/OpenRouter,
Gemini, Moonshot, Groq, Ollama). Sem essas variáveis, o resto do sistema funciona e a rota
de geração responde que o gerador não está configurado.

O LLM só recebe trechos do material. Cada cartão devolvido passa por uma checagem
determinística (`rag/fidelidade.py`): se as palavras da resposta não estão no trecho de
origem, o cartão é descartado. Todo cartão gerado nasce rascunho e precisa ser aprovado.

## Rotas principais
| Tela | Rotas |
|---|---|
| Login | `POST /api/cadastro`, `POST /api/login`, `POST /api/logout`, `GET /api/eu` |
| Documentos | `POST /api/documentos` (upload), `GET /api/documentos`, `GET /api/documentos/{id}/busca?topico=`, `POST /api/documentos/{id}/gerar` |
| Rascunhos | `GET /api/cartoes?status=rascunho`, `POST /api/trechos/{id}/cartoes`, `PATCH /api/cartoes/{id}`, `POST /api/cartoes/{id}/aprovar`, `DELETE /api/cartoes/{id}` |
| Hoje | `GET /api/hoje` |
| Sessão | `POST /api/sessao/iniciar`, `POST /api/cartoes/{id}/responder`, `POST /api/sessao/pausar`, `POST /api/sessao/encerrar` |
| Conta | `PATCH /api/eu` (modo foco), `GET /api/eu/exclusao`, `POST /api/eu/excluir` (pede a senha) |
| Progresso | `GET /api/progresso` (nível, sequência, dominados, conquistas), `GET /api/missoes` |

## Convenções (clean code)
Funções pequenas com um propósito, nomes claros, regra de negócio fora da camada web, teste para cada regra.
Commits direto na branch `dev`, com CI verde antes de cada push. A `main` recebe só versões estáveis (entregas das sprints, com tag `sprint-N`).
