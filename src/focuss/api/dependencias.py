"""Dependências injetadas nas rotas: banco, usuário logado, relógio e motor de busca.

Os objetos ficam em app.state (montados em criar_app), o que permite trocar tudo nos testes.
Sem `from __future__ import annotations`: o FastAPI precisa dos tipos reais.
"""

from collections.abc import Iterator
from datetime import date, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from focuss.dados.modelos import Usuario
from focuss.rag.geracao import ClienteLLM
from focuss.servicos.recuperacao import MotorBusca

CHAVE_USUARIO = "usuario_id"
CHAVE_INICIO_SESSAO = "inicio_sessao"


def sessao_banco(request: Request) -> Iterator[Session]:
    with request.app.state.fabrica_sessoes() as sessao:
        try:
            yield sessao
            sessao.commit()
        except Exception:
            sessao.rollback()
            raise


Banco = Annotated[Session, Depends(sessao_banco)]


def usuario_logado(request: Request, sessao: Banco) -> Usuario:
    usuario_id = request.session.get(CHAVE_USUARIO)
    usuario = sessao.get(Usuario, usuario_id) if usuario_id else None
    if usuario is None:
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar.")
    return usuario


Logado = Annotated[Usuario, Depends(usuario_logado)]


def agora(request: Request) -> datetime:
    """Momento atual com fuso (UTC). Nos testes, o relógio é fixo."""
    return request.app.state.relogio()


Agora = Annotated[datetime, Depends(agora)]


def hoje(momento: Agora) -> date:
    """Data local do servidor: o 'hoje' do aluno para a agenda SM-2."""
    return momento.astimezone().date()


Hoje = Annotated[date, Depends(hoje)]


def motor_busca(request: Request) -> MotorBusca:
    return request.app.state.motor_busca


Motor = Annotated[MotorBusca, Depends(motor_busca)]


def cliente_llm(request: Request) -> ClienteLLM:
    cliente = request.app.state.cliente_llm
    if cliente is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Gerador de cartões não configurado. Defina FOCUSS_LLM_URL e FOCUSS_LLM_MODELO.",
        )
    return cliente


LLM = Annotated[ClienteLLM, Depends(cliente_llm)]
