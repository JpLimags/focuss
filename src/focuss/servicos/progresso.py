"""Caso de uso: tela de Progresso (RF22), missões diárias (RF31) e conquistas (RF32)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from focuss.core import conquistas as regras_conquistas
from focuss.core import missoes as regras_missoes
from focuss.core.conquistas import Conquista, Estatisticas
from focuss.core.gamification import descanso_disponivel, progresso_no_nivel
from focuss.core.missoes import AndamentoDia, Missao
from focuss.core.sm2 import Botao
from focuss.dados.modelos import (
    Agendamento,
    ConquistaObtida,
    Documento,
    EtapaTrilha,
    Flashcard,
    RespostaCartao,
    StatusCartao,
    TentativaEtapa,
    Usuario,
)
from focuss.servicos.revisao import contar_para_hoje

DIAS_PARA_DOMINAR = 21  # cartão com intervalo SM-2 de 3 semanas ou mais conta como dominado


@dataclass(frozen=True)
class Progresso:
    nivel: int
    xp_total: int
    xp_no_nivel: int
    xp_para_proximo_nivel: int
    sequencia: int
    descanso_disponivel: bool
    documentos: int
    cartoes_aprovados: int
    cartoes_dominados: int
    revisoes: int


@dataclass(frozen=True)
class MissaoDoDia:
    missao: Missao
    progresso: int

    @property
    def concluida(self) -> bool:
        return self.progresso >= self.missao.meta


def estatisticas(sessao: Session, usuario: Usuario) -> Estatisticas:
    def contar(consulta) -> int:
        return sessao.scalar(select(func.count()).select_from(consulta.subquery())) or 0

    aprovados = (
        select(Flashcard.id)
        .join(Documento)
        .where(Documento.usuario_id == usuario.id, Flashcard.status == StatusCartao.APROVADO)
    )
    dominados = aprovados.join(Agendamento).where(
        Agendamento.intervalo_dias >= DIAS_PARA_DOMINAR
    )
    perfil = usuario.perfil
    return Estatisticas(
        documentos=contar(select(Documento.id).where(Documento.usuario_id == usuario.id)),
        cartoes_aprovados=contar(aprovados),
        cartoes_dominados=contar(dominados),
        revisoes=contar(_revisoes(usuario)),
        sequencia=perfil.sequencia if perfil else 0,
        nivel=perfil.nivel if perfil else 1,
        etapas_concluidas=contar(
            select(EtapaTrilha.id)
            .distinct()
            .join(TentativaEtapa)
            .join(Documento)
            .where(Documento.usuario_id == usuario.id, TentativaEtapa.aprovada.is_(True))
        ),
    )


def progresso(sessao: Session, usuario: Usuario, hoje: date) -> Progresso:
    est = estatisticas(sessao, usuario)
    perfil = usuario.perfil
    xp = perfil.xp_total if perfil else 0
    nivel, no_nivel, para_sair = progresso_no_nivel(xp)
    return Progresso(
        nivel=nivel,
        xp_total=xp,
        xp_no_nivel=no_nivel,
        xp_para_proximo_nivel=para_sair,
        sequencia=est.sequencia,
        descanso_disponivel=descanso_disponivel(hoje, perfil.descanso_usado_em if perfil else None),
        documentos=est.documentos,
        cartoes_aprovados=est.cartoes_aprovados,
        cartoes_dominados=est.cartoes_dominados,
        revisoes=est.revisoes,
    )


def verificar_conquistas(sessao: Session, usuario: Usuario) -> list[Conquista]:
    """Concede as conquistas recém-atingidas e devolve só as novas."""
    ja = {c.codigo for c in usuario.conquistas}
    novas = regras_conquistas.novas(estatisticas(sessao, usuario), ja)
    for conquista in novas:
        try:
            with sessao.begin_nested():
                sessao.add(ConquistaObtida(usuario_id=usuario.id, codigo=conquista.codigo))
        except IntegrityError:
            continue  # outra requisição concedeu ao mesmo tempo: a restrição única segura
    if novas:
        sessao.expire(usuario, ["conquistas"])
    return novas


def conquistas_do_usuario(usuario: Usuario) -> list[tuple[Conquista, datetime | None]]:
    """Todas as conquistas, com a data de quando foram obtidas (None = ainda não)."""
    obtidas = {c.codigo: c.concedida_em for c in usuario.conquistas}
    return [(c, obtidas.get(c.codigo)) for c in regras_conquistas.CONQUISTAS]


def missoes_de_hoje(sessao: Session, usuario: Usuario, hoje: date) -> list[MissaoDoDia]:
    andamento = andamento_do_dia(sessao, usuario, hoje)
    return [
        MissaoDoDia(m, regras_missoes.progresso(m, andamento))
        for m in regras_missoes.missoes_do_dia(hoje, usuario.id)
    ]


def andamento_do_dia(sessao: Session, usuario: Usuario, hoje: date) -> AndamentoDia:
    # Busca uma janela folgada em UTC e filtra pela data local, a mesma usada na agenda.
    desde = datetime.combine(hoje - timedelta(days=1), datetime.min.time(), UTC)
    respostas = [
        r
        for r in sessao.scalars(_revisoes(usuario).where(RespostaCartao.respondido_em >= desde))
        if _data_local(r.respondido_em) == hoje
    ]
    return AndamentoDia(
        revisoes=len(respostas),
        acertos=sum(r.botao in (Botao.BOM, Botao.FACIL) for r in respostas),
        restantes=contar_para_hoje(sessao, usuario, hoje),
    )


DIAS_ATIVIDADE = 28  # "Últimas 4 semanas" na tela de Progresso


def atividade(
    sessao: Session, usuario: Usuario, hoje: date, dias: int = DIAS_ATIVIDADE
) -> list[tuple[date, int]]:
    """XP ganho em cada um dos últimos `dias` dias (o último é hoje), do mais antigo ao atual."""
    inicio = hoje - timedelta(days=dias - 1)
    desde = datetime.combine(inicio - timedelta(days=1), datetime.min.time(), UTC)
    por_dia = {inicio + timedelta(days=i): 0 for i in range(dias)}
    for r in sessao.scalars(_revisoes(usuario).where(RespostaCartao.respondido_em >= desde)):
        dia = _data_local(r.respondido_em)
        if dia in por_dia:
            por_dia[dia] += r.xp_ganho
    tentativas = _tentativas_com_xp(usuario).where(TentativaEtapa.finalizada_em >= desde)
    for t in sessao.scalars(tentativas):
        dia = _data_local(t.finalizada_em)
        if dia in por_dia:
            por_dia[dia] += t.xp_ganho
    return list(por_dia.items())


def _tentativas_com_xp(usuario: Usuario):
    return (
        select(TentativaEtapa)
        .join(EtapaTrilha)
        .join(Documento)
        .where(Documento.usuario_id == usuario.id, TentativaEtapa.xp_ganho > 0)
    )


def resumo_para_exclusao(sessao: Session, usuario: Usuario) -> dict[str, int]:
    """O que será apagado junto com a conta (mostrado antes da confirmação, RF03)."""
    est = estatisticas(sessao, usuario)
    cartoes = sessao.scalar(
        select(func.count(Flashcard.id)).join(Documento).where(Documento.usuario_id == usuario.id)
    )
    return {
        "documentos": est.documentos,
        "cartoes": cartoes or 0,
        "revisoes": est.revisoes,
        "xp_total": usuario.perfil.xp_total if usuario.perfil else 0,
        "conquistas": len(usuario.conquistas),
    }


def _revisoes(usuario: Usuario):
    return (
        select(RespostaCartao)
        .join(Flashcard)
        .join(Documento)
        .where(Documento.usuario_id == usuario.id, RespostaCartao.revisao_agendada.is_(True))
    )


def _data_local(momento: datetime) -> date:
    if momento.tzinfo is None:  # o SQLite devolve sem fuso; gravamos sempre em UTC
        momento = momento.replace(tzinfo=UTC)
    return momento.astimezone().date()
