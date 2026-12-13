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
from focuss.servicos import sessoes
from focuss.servicos.limites import Limites, Ocupado
from focuss.servicos.recuperacao import MotorBusca

CHAVE_LOGIN = "login"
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


def agora(request: Request) -> datetime:
    """Momento atual com fuso (UTC). Nos testes, o relógio é fixo."""
    return request.app.state.relogio()


Agora = Annotated[datetime, Depends(agora)]


def usuario_logado(request: Request, sessao: Banco, momento: Agora) -> Usuario:
    codigo = request.session.get(CHAVE_LOGIN)
    usuario = sessoes.usuario_da_sessao(sessao, codigo, momento) if codigo else None
    if usuario is None:
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar.")
    return usuario


Logado = Annotated[Usuario, Depends(usuario_logado)]


def limites(request: Request) -> Limites:
    return request.app.state.limites


Freios = Annotated[Limites, Depends(limites)]


def endereco(request: Request) -> str:
    """IP de quem pediu. Atrás do túnel, o uvicorn só o conhece com FORWARDED_ALLOW_IPS."""
    return request.client.host if request.client else ""


Endereco = Annotated[str, Depends(endereco)]


def muitos_pedidos(mensagem: str) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, mensagem)


def hoje(momento: Agora) -> date:
    """Data local do servidor: o 'hoje' do aluno para a agenda SM-2."""
    return momento.astimezone().date()


Hoje = Annotated[date, Depends(hoje)]


def motor_busca(request: Request) -> MotorBusca:
    return request.app.state.motor_busca


Motor = Annotated[MotorBusca, Depends(motor_busca)]


def cliente_llm(
    request: Request, usuario: Logado, freios: Freios, momento: Agora
) -> Iterator[ClienteLLM]:
    """Entrega a IA para esta conta, segurando uma vaga na fila até o pedido terminar."""
    cliente = request.app.state.cliente_llm
    if cliente is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Gerador de cartões não configurado. Defina FOCUSS_LLM_URL e FOCUSS_LLM_MODELO.",
        )
    if not freios.geracao.permitir(str(usuario.id), momento):
        raise muitos_pedidos(
            f"Você já usou a IA {freios.geracao.maximo} vezes na última hora. Tente mais tarde."
        )
    try:
        with freios.vagas_ia.ocupar(usuario.id):
            yield cliente
    except Ocupado as erro:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "A IA está ocupada agora. Espere um minuto e tente de novo.",
        ) from erro


LLM = Annotated[ClienteLLM, Depends(cliente_llm)]
