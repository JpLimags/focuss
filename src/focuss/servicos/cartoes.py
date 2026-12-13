"""Caso de uso: rascunhos de flashcards (RF09-10).

Todo cartão nasce rascunho, preso a um trecho do material. Só entra em revisão
depois que o aluno aprova.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from focuss.dados.modelos import Documento, Flashcard, StatusCartao, Trecho, Usuario

TAMANHO_MAXIMO_PERGUNTA = 500
TAMANHO_MAXIMO_RESPOSTA = 1000


class ErroCartao(Exception):
    """Erro com mensagem pronta para mostrar ao aluno."""


class NaoEncontrado(ErroCartao):
    pass


def criar_rascunho(sessao: Session, trecho: Trecho, pergunta: str, resposta: str) -> Flashcard:
    pergunta, resposta = _validar(pergunta, resposta)
    cartao = Flashcard(
        documento_id=trecho.documento_id, trecho=trecho, pergunta=pergunta, resposta=resposta
    )
    sessao.add(cartao)
    sessao.flush()
    return cartao


def trecho_do_usuario(sessao: Session, usuario: Usuario, trecho_id: int) -> Trecho:
    trecho = sessao.scalar(
        select(Trecho)
        .join(Documento)
        .where(Trecho.id == trecho_id, Documento.usuario_id == usuario.id)
    )
    if trecho is None:
        raise NaoEncontrado("Trecho não encontrado.")
    return trecho


def cartao_do_usuario(sessao: Session, usuario: Usuario, cartao_id: int) -> Flashcard:
    cartao = sessao.scalar(
        select(Flashcard)
        .join(Documento)
        .where(Flashcard.id == cartao_id, Documento.usuario_id == usuario.id)
    )
    if cartao is None:
        raise NaoEncontrado("Cartão não encontrado.")
    return cartao


def listar(
    sessao: Session,
    usuario: Usuario,
    status: StatusCartao | None = None,
    documento_id: int | None = None,
) -> list[Flashcard]:
    consulta = select(Flashcard).join(Documento).where(Documento.usuario_id == usuario.id)
    if status is not None:
        consulta = consulta.where(Flashcard.status == status)
    if documento_id is not None:
        consulta = consulta.where(Flashcard.documento_id == documento_id)
    return list(sessao.scalars(consulta.order_by(Flashcard.id)))


def editar(
    sessao: Session, usuario: Usuario, cartao_id: int, pergunta: str, resposta: str
) -> Flashcard:
    """Edita o texto. Não mexe no agendamento: o histórico de revisão continua valendo."""
    cartao = cartao_do_usuario(sessao, usuario, cartao_id)
    cartao.pergunta, cartao.resposta = _validar(pergunta, resposta)
    return cartao


def aprovar(sessao: Session, usuario: Usuario, cartao_id: int, hoje: date) -> Flashcard:
    cartao = cartao_do_usuario(sessao, usuario, cartao_id)
    cartao.aprovar(hoje)
    sessao.flush()
    return cartao


def excluir(sessao: Session, usuario: Usuario, cartao_id: int) -> None:
    sessao.delete(cartao_do_usuario(sessao, usuario, cartao_id))
    sessao.flush()


def _validar(pergunta: str, resposta: str) -> tuple[str, str]:
    pergunta, resposta = pergunta.strip(), resposta.strip()
    if not pergunta or not resposta:
        raise ErroCartao("Pergunta e resposta não podem ficar vazias.")
    if len(pergunta) > TAMANHO_MAXIMO_PERGUNTA:
        raise ErroCartao(f"A pergunta passa de {TAMANHO_MAXIMO_PERGUNTA} caracteres.")
    if len(resposta) > TAMANHO_MAXIMO_RESPOSTA:
        raise ErroCartao(f"A resposta passa de {TAMANHO_MAXIMO_RESPOSTA} caracteres.")
    return pergunta, resposta
