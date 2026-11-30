"""Tela Hoje e sessão de revisão (RF15-21, RF28).

O início da sessão fica no cookie de sessão; pausar mostra o resumo e mantém a
sessão aberta, encerrar mostra o resumo e fecha.
"""

from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, status

from focuss.api.dependencias import CHAVE_INICIO_SESSAO, Agora, Banco, Hoje, Logado
from focuss.api.esquemas import (
    CartaoSaida,
    ConquistaSaida,
    DadosResposta,
    HojeSaida,
    RespostaSaida,
    ResumoSaida,
)
from focuss.core.sm2 import Botao
from focuss.dados.modelos import StatusCartao
from focuss.servicos import cartoes, progresso, revisao
from focuss.servicos.cartoes import ErroCartao, NaoEncontrado

router = APIRouter(prefix="/api", tags=["revisão"])


@router.get("/hoje")
def rota_hoje(usuario: Logado, sessao: Banco, hoje: Hoje) -> HojeSaida:
    perfil = usuario.perfil
    return HojeSaida(
        pendentes=revisao.contar_para_hoje(sessao, usuario, hoje),
        rascunhos=len(cartoes.listar(sessao, usuario, StatusCartao.RASCUNHO)),
        nivel=perfil.nivel if perfil else 1,
        xp_total=perfil.xp_total if perfil else 0,
        sequencia=perfil.sequencia if perfil else 0,
        modo_foco=usuario.modo_foco,
    )


@router.post("/sessao/iniciar")
def rota_iniciar(
    request: Request, usuario: Logado, sessao: Banco, hoje: Hoje, agora: Agora
) -> list[CartaoSaida]:
    """Botão 'Começar sessão': abre a sessão e devolve a fila de cartões (um por vez na tela)."""
    request.session[CHAVE_INICIO_SESSAO] = agora.isoformat()
    return [CartaoSaida.de(c) for c in revisao.cartoes_para_hoje(sessao, usuario, hoje)]


@router.post("/cartoes/{cartao_id}/responder")
def rota_responder(
    cartao_id: int,
    dados: DadosResposta,
    request: Request,
    usuario: Logado,
    sessao: Banco,
    hoje: Hoje,
    agora: Agora,
) -> RespostaSaida:
    try:
        r = revisao.responder(
            sessao, usuario, cartao_id, Botao[dados.botao], hoje, _inicio(request), agora
        )
    except NaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(erro)) from erro
    except ErroCartao as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    novas = progresso.verificar_conquistas(sessao, usuario) if r.contou else []
    return RespostaSaida(
        **r.__dict__,
        novas_conquistas=[
            ConquistaSaida(codigo=c.codigo, titulo=c.titulo, descricao=c.descricao, obtida=True)
            for c in novas
        ],
    )


@router.post("/sessao/pausar")
def rota_pausar(
    request: Request, usuario: Logado, sessao: Banco, hoje: Hoje, agora: Agora
) -> ResumoSaida:
    return _resumo(request, usuario, sessao, hoje, agora)


@router.post("/sessao/encerrar")
def rota_encerrar(
    request: Request, usuario: Logado, sessao: Banco, hoje: Hoje, agora: Agora
) -> ResumoSaida:
    resumo = _resumo(request, usuario, sessao, hoje, agora)
    request.session.pop(CHAVE_INICIO_SESSAO, None)
    return resumo


def _inicio(request: Request) -> datetime | None:
    valor = request.session.get(CHAVE_INICIO_SESSAO)
    return datetime.fromisoformat(valor) if valor else None


def _resumo(request, usuario, sessao, hoje, agora) -> ResumoSaida:
    inicio = _inicio(request)
    if inicio is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nenhuma sessão em andamento.")
    r = revisao.resumo_da_sessao(sessao, usuario, inicio, agora, hoje)
    return ResumoSaida(**r.__dict__, mensagem=r.mensagem)
