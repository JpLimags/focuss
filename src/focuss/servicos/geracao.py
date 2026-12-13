"""Caso de uso: gerar rascunhos de cartões a partir de um documento (RF08, UC)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from focuss.dados.modelos import Documento, Flashcard
from focuss.rag.geracao import ClienteLLM, TrechoParaGerar, gerar_cartoes
from focuss.rag.qualidade import trecho_util
from focuss.servicos.cartoes import criar_rascunho
from focuss.servicos.recuperacao import MotorBusca

TRECHOS_POR_PEDIDO = 6


@dataclass(frozen=True)
class ResultadoRascunhos:
    rascunhos: list[Flashcard]
    descartados: int


def gerar_rascunhos(
    sessao: Session,
    documento: Documento,
    motor: MotorBusca,
    cliente: ClienteLLM,
    topico: str | None = None,
    quantidade: int = 5,
) -> ResultadoRascunhos:
    """Com tópico: usa os trechos mais parecidos. Sem tópico: trechos espalhados pelo documento."""
    # Sumário, índice e trechos quase vazios não vão para o LLM: só geravam cartões ruins.
    if topico and topico.strip():
        achados = motor.buscar(sessao, documento, topico, 2 * TRECHOS_POR_PEDIDO)
        trechos = [t for t, _ in achados if trecho_util(t.texto)][:TRECHOS_POR_PEDIDO]
    else:
        uteis = [t for t in documento.trechos if trecho_util(t.texto)]
        trechos = _espalhados(uteis, TRECHOS_POR_PEDIDO)
    resultado = gerar_cartoes(
        cliente, [TrechoParaGerar(t.id, t.texto) for t in trechos], quantidade
    )
    por_id = {t.id: t for t in trechos}
    existentes = {c.pergunta.strip().lower() for c in documento.flashcards}
    novos = [c for c in resultado.cartoes if c.pergunta.lower() not in existentes]
    rascunhos = [criar_rascunho(sessao, por_id[c.trecho_id], c.pergunta, c.resposta) for c in novos]
    descartados = resultado.descartados + len(resultado.cartoes) - len(novos)
    return ResultadoRascunhos(rascunhos, descartados)


def _espalhados(trechos: list, quantos: int) -> list:
    if len(trechos) <= quantos:
        return list(trechos)
    passo = len(trechos) / quantos
    return [trechos[int(i * passo)] for i in range(quantos)]
