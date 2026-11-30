"""API web (FastAPI). Só traduz HTTP para os casos de uso em focuss.servicos.

Rodar: uvicorn focuss.api.app:criar_app --factory --reload
"""

import os
import secrets
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from focuss.api.rotas import cartoes, contas, documentos, progresso, revisao
from focuss.dados.banco import criar_engine, criar_tabelas, fabrica_de_sessoes
from focuss.rag.embeddings import CodificadorSentenceTransformers
from focuss.rag.geracao import ClienteLLM, cliente_do_ambiente
from focuss.rag.vetorial import ArmazenamentoFaiss
from focuss.servicos.recuperacao import MotorBusca

PASTA_WEB = Path(__file__).resolve().parent.parent / "web"


def motor_busca_padrao() -> MotorBusca:
    pasta = os.environ.get("FOCUSS_INDICES", "data/indices")
    return MotorBusca(ArmazenamentoFaiss(pasta), CodificadorSentenceTransformers)


def _agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def criar_app(
    url_banco: str | None = None,
    chave_secreta: str | None = None,
    motor_busca: MotorBusca | None = None,
    relogio: Callable[[], datetime] = _agora_utc,
    cliente_llm: ClienteLLM | None = None,
) -> FastAPI:
    load_dotenv()  # lê o .env da pasta atual, se existir (não sobrescreve o ambiente)
    engine = criar_engine(url_banco)
    criar_tabelas(engine)

    app = FastAPI(title="Focuss")
    app.state.fabrica_sessoes = fabrica_de_sessoes(engine)
    app.state.motor_busca = motor_busca or motor_busca_padrao()
    app.state.relogio = relogio
    app.state.cliente_llm = cliente_llm or cliente_do_ambiente()

    chave = chave_secreta or os.environ.get("FOCUSS_SECRET_KEY") or secrets.token_hex(32)
    app.add_middleware(SessionMiddleware, secret_key=chave, same_site="lax", https_only=False)

    for modulo in (contas, documentos, cartoes, revisao, progresso):
        app.include_router(modulo.router)
    # Front-end (HTML, CSS e JS puros) em "/". Montado por último: as rotas /api vêm antes.
    app.mount("/", StaticFiles(directory=PASTA_WEB, html=True), name="web")
    return app
