"""Caso de uso: tela Hoje e sessão de revisão (RF15-21, RF28, UC14).

Junta as regras do core (SM-2, XP, sequência, pausa) com o banco. Uma resposta
só conta para agenda, XP e sequência se o cartão estava vencido (anti-farm, RF35).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from focuss.core import sm2
from focuss.core.gamification import atualizar_sequencia, nivel_do_xp, xp_da_resposta
from focuss.core.sessao import LIMITE_CARTOES_SESSAO, Resumo, deve_sugerir_pausa, resumir
from focuss.core.sm2 import Botao
from focuss.dados.modelos import (
    Agendamento,
    Documento,
    Flashcard,
    PerfilJogador,
    RespostaCartao,
    StatusCartao,
    Usuario,
)
from focuss.servicos.cartoes import ErroCartao, cartao_do_usuario


@dataclass(frozen=True)
class ResultadoResposta:
    xp_ganho: int
    contou: bool  # False quando o cartão não estava vencido (resposta extra, sem XP)
    proxima_revisao: date
    xp_total: int
    nivel: int
    subiu_de_nivel: bool
    sequencia: int
    sugerir_pausa: bool


def _vencidos(usuario: Usuario, hoje: date):
    return (
        select(Flashcard)
        .join(Documento)
        .join(Agendamento)
        .where(
            Documento.usuario_id == usuario.id,
            Flashcard.status == StatusCartao.APROVADO,
            Agendamento.proxima_revisao <= hoje,
        )
    )


def contar_para_hoje(sessao: Session, usuario: Usuario, hoje: date) -> int:
    subconsulta = _vencidos(usuario, hoje).subquery()
    return sessao.scalar(select(func.count()).select_from(subconsulta)) or 0


def cartoes_para_hoje(
    sessao: Session, usuario: Usuario, hoje: date, limite: int = LIMITE_CARTOES_SESSAO
) -> list[Flashcard]:
    """Os mais atrasados primeiro; o limite mantém a sessão curta."""
    consulta = _vencidos(usuario, hoje).order_by(Agendamento.proxima_revisao, Flashcard.id)
    return list(sessao.scalars(consulta.limit(limite)))


def responder(
    sessao: Session,
    usuario: Usuario,
    cartao_id: int,
    botao: Botao,
    hoje: date,
    inicio_sessao: datetime | None = None,
    agora: datetime | None = None,
) -> ResultadoResposta:
    agora = agora or datetime.now(timezone.utc)
    cartao = cartao_do_usuario(sessao, usuario, cartao_id)
    if not cartao.aprovado or cartao.agendamento is None:
        raise ErroCartao("Aprove o cartão antes de revisar.")
    perfil = _perfil(sessao, usuario)
    agendamento = cartao.agendamento
    vencido = agendamento.proxima_revisao is not None and agendamento.proxima_revisao <= hoje

    xp = xp_da_resposta(botao, revisao_agendada=vencido, aprovado=True)
    nivel_antes = perfil.nivel
    if vencido:
        agendamento.aplicar(sm2.calcular(agendamento.para_dominio(), botao.value, hoje))
        perfil.xp_total += xp
        # TODO(RN): descanso livre semanal ainda não é controlado; por ora, sempre False.
        perfil.sequencia = atualizar_sequencia(perfil.sequencia, perfil.ultimo_dia_estudo, hoje)
        perfil.ultimo_dia_estudo = hoje
    cartao.respostas.append(
        RespostaCartao(botao=botao, revisao_agendada=vencido, xp_ganho=xp, respondido_em=agora)
    )
    sessao.flush()

    respondidos, minutos = _andamento(sessao, usuario, inicio_sessao, agora)
    return ResultadoResposta(
        xp_ganho=xp,
        contou=vencido,
        proxima_revisao=agendamento.proxima_revisao,
        xp_total=perfil.xp_total,
        nivel=perfil.nivel,
        subiu_de_nivel=nivel_do_xp(perfil.xp_total) > nivel_antes,
        sequencia=perfil.sequencia,
        sugerir_pausa=deve_sugerir_pausa(respondidos, minutos),
    )


def resumo_da_sessao(
    sessao: Session, usuario: Usuario, inicio: datetime, agora: datetime, hoje: date
) -> Resumo:
    respostas = list(sessao.scalars(_respostas_desde(usuario, inicio)))
    return resumir(
        botoes=[r.botao for r in respostas],
        xp_ganho=sum(r.xp_ganho for r in respostas),
        minutos=_minutos(inicio, agora),
        restantes=contar_para_hoje(sessao, usuario, hoje),
    )


def _perfil(sessao: Session, usuario: Usuario) -> PerfilJogador:
    if usuario.perfil is None:
        usuario.perfil = PerfilJogador(xp_total=0, sequencia=0)
        sessao.flush()
    return usuario.perfil


def _respostas_desde(usuario: Usuario, inicio: datetime):
    return (
        select(RespostaCartao)
        .join(Flashcard)
        .join(Documento)
        .where(Documento.usuario_id == usuario.id, RespostaCartao.respondido_em >= inicio)
        .order_by(RespostaCartao.id)
    )


def _andamento(
    sessao: Session, usuario: Usuario, inicio: datetime | None, agora: datetime
) -> tuple[int, float]:
    if inicio is None:
        return 0, 0.0
    subconsulta = _respostas_desde(usuario, inicio).subquery()
    respondidos = sessao.scalar(select(func.count()).select_from(subconsulta)) or 0
    return respondidos, _minutos(inicio, agora)


def _minutos(inicio: datetime, agora: datetime) -> float:
    return max(0.0, (agora - inicio).total_seconds() / 60)
