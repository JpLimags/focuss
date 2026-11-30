"""Caso de uso: trilha de conhecimento (montar etapas, gerar itens, responder, concluir).

Fluxo do aluno: monta a trilha de um material (etapas na ordem do PDF), gera os itens de
uma etapa com o LLM, aprova os rascunhos e faz a etapa. Cada resposta é corrigida na
hora, com o trecho de origem; ao terminar, acertar 70% conclui a etapa e libera a próxima.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from focuss.core import trilha as regras
from focuss.core.gamification import avancar_sequencia, nivel_do_xp
from focuss.dados.modelos import (
    Documento,
    EtapaTrilha,
    ItemTrilha,
    PerfilJogador,
    RespostaItem,
    TentativaEtapa,
    Trecho,
    Usuario,
)
from focuss.rag.geracao import ClienteLLM, TrechoParaGerar
from focuss.rag.geracao_itens import gerar_itens
from focuss.rag.qualidade import trecho_util

TRECHOS_POR_PEDIDO = 6


class ErroTrilha(Exception):
    """Erro com mensagem pronta para mostrar ao aluno."""


class NaoEncontrado(ErroTrilha):
    pass


class JaRespondido(ErroTrilha):
    pass


@dataclass(frozen=True)
class SituacaoEtapa:
    etapa: EtapaTrilha
    liberada: bool
    concluida: bool
    itens_aprovados: int
    rascunhos: int
    melhor_acertos: int | None  # da melhor tentativa finalizada (None = nunca fez)
    melhor_total: int | None


@dataclass(frozen=True)
class Correcao:
    correta: bool
    item: ItemTrilha


@dataclass(frozen=True)
class ResultadoTentativa:
    acertos: int
    total: int
    passou: bool
    acertos_para_passar: int
    xp_ganho: int
    primeira_conclusao: bool
    xp_total: int
    nivel: int
    subiu_de_nivel: bool
    sequencia: int
    proxima_etapa_id: int | None  # liberada agora ou já antes; None se era a última


# ---------- montar e consultar ----------


def montar_trilha(sessao: Session, documento: Documento) -> list[EtapaTrilha]:
    """Divide o material em etapas. Se a trilha já existe, devolve a mesma."""
    if documento.etapas:
        return list(documento.etapas)
    uteis = [t for t in documento.trechos if trecho_util(t.texto)]
    for numero, faixa in enumerate(regras.dividir_em_etapas(len(uteis))):
        grupo = uteis[faixa.inicio : faixa.fim]
        documento.etapas.append(
            EtapaTrilha(
                ordem=numero,
                titulo=regras.titulo_da_etapa(numero + 1, grupo[0].pagina, grupo[-1].pagina),
                ordem_inicio=grupo[0].ordem,
                ordem_fim=grupo[-1].ordem + 1,
            )
        )
    sessao.flush()
    return list(documento.etapas)


def situacao(documento: Documento) -> list[SituacaoEtapa]:
    concluidas = {e.ordem for e in documento.etapas if e.concluida}
    resultado = []
    for etapa in documento.etapas:
        finalizadas = [t for t in etapa.tentativas if t.finalizada_em is not None]
        melhor = max(finalizadas, key=lambda t: (t.acertos / t.total, t.id), default=None)
        resultado.append(
            SituacaoEtapa(
                etapa=etapa,
                liberada=regras.etapa_liberada(etapa.ordem, concluidas),
                concluida=etapa.ordem in concluidas,
                itens_aprovados=len(etapa.itens_aprovados),
                rascunhos=sum(not i.aprovado for i in etapa.itens),
                melhor_acertos=melhor.acertos if melhor else None,
                melhor_total=melhor.total if melhor else None,
            )
        )
    return resultado


def documentos_do_usuario(sessao: Session, usuario: Usuario) -> list[Documento]:
    return list(
        sessao.scalars(
            select(Documento)
            .where(Documento.usuario_id == usuario.id)
            .order_by(Documento.enviado_em.desc())
        )
    )


def etapa_do_usuario(sessao: Session, usuario: Usuario, etapa_id: int) -> EtapaTrilha:
    etapa = sessao.scalar(
        select(EtapaTrilha)
        .join(Documento)
        .where(EtapaTrilha.id == etapa_id, Documento.usuario_id == usuario.id)
    )
    if etapa is None:
        raise NaoEncontrado("Etapa não encontrada.")
    return etapa


def item_do_usuario(sessao: Session, usuario: Usuario, item_id: int) -> ItemTrilha:
    item = sessao.scalar(
        select(ItemTrilha)
        .join(EtapaTrilha)
        .join(Documento)
        .where(ItemTrilha.id == item_id, Documento.usuario_id == usuario.id)
    )
    if item is None:
        raise NaoEncontrado("Item não encontrado.")
    return item


def tentativa_do_usuario(sessao: Session, usuario: Usuario, tentativa_id: int) -> TentativaEtapa:
    tentativa = sessao.scalar(
        select(TentativaEtapa)
        .join(EtapaTrilha)
        .join(Documento)
        .where(TentativaEtapa.id == tentativa_id, Documento.usuario_id == usuario.id)
    )
    if tentativa is None:
        raise NaoEncontrado("Tentativa não encontrada.")
    return tentativa


# ---------- itens: gerar, aprovar, excluir ----------


def trechos_da_etapa(sessao: Session, etapa: EtapaTrilha) -> list[Trecho]:
    return list(
        sessao.scalars(
            select(Trecho)
            .where(
                Trecho.documento_id == etapa.documento_id,
                Trecho.ordem >= etapa.ordem_inicio,
                Trecho.ordem < etapa.ordem_fim,
            )
            .order_by(Trecho.ordem)
        )
    )


def gerar_itens_da_etapa(
    sessao: Session,
    etapa: EtapaTrilha,
    cliente: ClienteLLM,
    quantidade: int = 6,
    sorteio: random.Random | None = None,
) -> tuple[list[ItemTrilha], int]:
    """Gera rascunhos com o LLM a partir dos trechos da etapa. Devolve (novos, descartados)."""
    uteis = [t for t in trechos_da_etapa(sessao, etapa) if trecho_util(t.texto)]
    trechos = _espalhados(uteis, TRECHOS_POR_PEDIDO)
    resultado = gerar_itens(
        cliente, [TrechoParaGerar(t.id, t.texto) for t in trechos], quantidade, sorteio
    )
    existentes = {regras.normalizar(i.enunciado) for i in etapa.itens}
    novos = []
    for gerado in resultado.itens:
        if regras.normalizar(gerado.enunciado) in existentes:
            continue
        item = ItemTrilha(
            trecho_id=gerado.trecho_id,
            tipo=gerado.tipo,
            enunciado=gerado.enunciado,
            alternativas=gerado.alternativas,
            gabarito=gerado.gabarito,
        )
        etapa.itens.append(item)
        novos.append(item)
    sessao.flush()
    return novos, resultado.descartados + len(resultado.itens) - len(novos)


def aprovar_item(sessao: Session, usuario: Usuario, item_id: int) -> ItemTrilha:
    item = item_do_usuario(sessao, usuario, item_id)
    item.aprovado = True
    return item


def aprovar_todos(sessao: Session, usuario: Usuario, etapa_id: int) -> int:
    etapa = etapa_do_usuario(sessao, usuario, etapa_id)
    rascunhos = [i for i in etapa.itens if not i.aprovado]
    for item in rascunhos:
        item.aprovado = True
    return len(rascunhos)


def excluir_item(sessao: Session, usuario: Usuario, item_id: int) -> None:
    sessao.delete(item_do_usuario(sessao, usuario, item_id))
    sessao.flush()


# ---------- fazer a etapa ----------


def iniciar(
    sessao: Session,
    usuario: Usuario,
    etapa_id: int,
    agora: datetime,
    sorteio: random.Random | None = None,
) -> tuple[TentativaEtapa, list[ItemTrilha]]:
    etapa = etapa_do_usuario(sessao, usuario, etapa_id)
    concluidas = {e.ordem for e in etapa.documento.etapas if e.concluida}
    if not regras.etapa_liberada(etapa.ordem, concluidas):
        raise ErroTrilha("Conclua a etapa anterior para liberar esta.")
    itens = etapa.itens_aprovados
    if len(itens) < regras.ITENS_MINIMOS_PARA_JOGAR:
        raise ErroTrilha(
            f"Aprove pelo menos {regras.ITENS_MINIMOS_PARA_JOGAR} itens para fazer esta etapa."
        )
    tentativa = TentativaEtapa(total=len(itens), iniciada_em=agora)
    etapa.tentativas.append(tentativa)
    sessao.flush()
    itens = list(itens)
    (sorteio or random.Random()).shuffle(itens)
    return tentativa, itens


def responder(
    sessao: Session,
    usuario: Usuario,
    tentativa_id: int,
    item_id: int,
    resposta: str,
    agora: datetime,
) -> Correcao:
    tentativa = tentativa_do_usuario(sessao, usuario, tentativa_id)
    if tentativa.finalizada_em is not None:
        raise ErroTrilha("Esta tentativa já terminou. Comece a etapa de novo.")
    item = next((i for i in tentativa.etapa.itens_aprovados if i.id == item_id), None)
    if item is None:
        raise NaoEncontrado("Item não encontrado nesta etapa.")
    if any(r.item_id == item_id for r in tentativa.respostas):
        raise JaRespondido("Você já respondeu este item.")
    correta = regras.corrigir(item.tipo, item.gabarito, resposta)
    tentativa.respostas.append(
        RespostaItem(item_id=item_id, resposta=resposta[:200], correta=correta, respondido_em=agora)
    )
    sessao.flush()
    return Correcao(correta, item)


def finalizar(
    sessao: Session, usuario: Usuario, tentativa_id: int, hoje: date, agora: datetime
) -> ResultadoTentativa:
    """Fecha a tentativa. Itens sem resposta contam como erro."""
    tentativa = tentativa_do_usuario(sessao, usuario, tentativa_id)
    if tentativa.finalizada_em is not None:
        raise ErroTrilha("Esta tentativa já terminou.")
    etapa = tentativa.etapa
    ja_concluida = etapa.concluida
    acertos = sum(r.correta for r in tentativa.respostas)
    xp = regras.xp_da_tentativa(acertos, tentativa.total, ja_concluida)

    tentativa.acertos = acertos
    tentativa.aprovada = regras.passou(acertos, tentativa.total)
    tentativa.xp_ganho = xp
    tentativa.finalizada_em = agora

    perfil = _perfil(sessao, usuario)
    nivel_antes = perfil.nivel
    perfil.xp_total += xp
    if tentativa.respostas:  # fez a etapa de verdade: conta como dia de estudo
        perfil.sequencia, perfil.descanso_usado_em = avancar_sequencia(
            perfil.sequencia, perfil.ultimo_dia_estudo, hoje, perfil.descanso_usado_em
        )
        perfil.ultimo_dia_estudo = hoje
    sessao.flush()

    seguinte = next((e for e in etapa.documento.etapas if e.ordem == etapa.ordem + 1), None)
    liberou = seguinte is not None and (tentativa.aprovada or ja_concluida)
    return ResultadoTentativa(
        acertos=acertos,
        total=tentativa.total,
        passou=tentativa.aprovada,
        acertos_para_passar=regras.acertos_para_passar(tentativa.total),
        xp_ganho=xp,
        primeira_conclusao=tentativa.aprovada and not ja_concluida,
        xp_total=perfil.xp_total,
        nivel=perfil.nivel,
        subiu_de_nivel=nivel_do_xp(perfil.xp_total) > nivel_antes,
        sequencia=perfil.sequencia,
        proxima_etapa_id=seguinte.id if liberou else None,
    )


def _perfil(sessao: Session, usuario: Usuario) -> PerfilJogador:
    if usuario.perfil is None:
        usuario.perfil = PerfilJogador(xp_total=0, sequencia=0)
        sessao.flush()
    return usuario.perfil


def _espalhados(trechos: list, quantos: int) -> list:
    if len(trechos) <= quantos:
        return list(trechos)
    passo = len(trechos) / quantos
    return [trechos[int(i * passo)] for i in range(quantos)]
