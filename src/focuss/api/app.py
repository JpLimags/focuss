"""API web (FastAPI). Só traduz HTTP para os casos de uso em focuss.servicos.

Rodar: uvicorn focuss.api.app:criar_app --factory --reload
"""

import os
import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from focuss.api.protecao import Protecao
from focuss.api.rotas import cartoes, contas, documentos, progresso, revisao, trilha
from focuss.dados.banco import criar_engine, criar_tabelas, fabrica_de_sessoes
from focuss.rag.embeddings import CodificadorSentenceTransformers
from focuss.rag.geracao import ClienteLLM, cliente_do_ambiente
from focuss.rag.vetorial import ArmazenamentoFaiss
from focuss.servicos.email import Carteiro, carteiro_do_ambiente
from focuss.servicos.limites import Limites
from focuss.servicos.recuperacao import MotorBusca

PASTA_WEB = Path(__file__).resolve().parent.parent / "web"


def motor_busca_padrao() -> MotorBusca:
    pasta = os.environ.get("FOCUSS_INDICES", "data/indices")
    return MotorBusca(ArmazenamentoFaiss(pasta), CodificadorSentenceTransformers)


def _agora_utc() -> datetime:
    return datetime.now(UTC)


def criar_app(
    url_banco: str | None = None,
    chave_secreta: str | None = None,
    motor_busca: MotorBusca | None = None,
    relogio: Callable[[], datetime] = _agora_utc,
    cliente_llm: ClienteLLM | None = None,
    carteiro: Carteiro | None = None,
) -> FastAPI:
    load_dotenv()  # lê o .env da pasta atual, se existir (não sobrescreve o ambiente)
    engine = criar_engine(url_banco)
    criar_tabelas(engine)

    # FOCUSS_HTTPS=1 na hospedagem: o cookie de login só viaja por https, a chave passa a ser
    # obrigatória (a aleatória mudaria a cada reinício e derrubaria todo mundo) e a
    # documentação das rotas sai do ar.
    https = os.environ.get("FOCUSS_HTTPS") == "1"
    chave = chave_secreta or os.environ.get("FOCUSS_SECRET_KEY")
    if https and not chave:
        raise RuntimeError("Defina FOCUSS_SECRET_KEY para rodar com FOCUSS_HTTPS=1.")

    app = FastAPI(
        title="Focuss",
        docs_url=None if https else "/docs",
        redoc_url=None,
        openapi_url=None if https else "/openapi.json",
    )
    app.state.fabrica_sessoes = fabrica_de_sessoes(engine)
    app.state.motor_busca = motor_busca or motor_busca_padrao()
    app.state.relogio = relogio
    app.state.limites = Limites()
    app.state.cliente_llm = cliente_llm or cliente_do_ambiente()
    app.state.carteiro = carteiro or carteiro_do_ambiente()
    # Endereço usado nos links enviados por e-mail. Vem da configuração, nunca do pedido
    # (o cabeçalho Host pode ser forjado para mandar o link a outro site).
    url_base = os.environ.get("FOCUSS_URL_BASE") or "http://127.0.0.1:8000"
    app.state.url_base = url_base.rstrip("/")

    app.add_middleware(
        SessionMiddleware,
        secret_key=chave or secrets.token_hex(32),
        same_site="lax",
        https_only=https,
    )
    app.add_middleware(Protecao, https=https)  # por último: é a primeira a ver o pedido

    for modulo in (contas, documentos, cartoes, revisao, progresso, trilha):
        app.include_router(modulo.router)
    # Front-end (HTML, CSS e JS puros) em "/". Montado por último: as rotas /api vêm antes.
    app.mount("/", StaticFiles(directory=PASTA_WEB, html=True), name="web")
    return app
