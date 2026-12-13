"""Caso de uso: recuperar a senha por e-mail (RF02).

Fluxo: o aluno informa o e-mail; se a conta existe, geramos um token aleatório, guardamos
só o hash dele e enviamos um link com o token. O link vale por 30 minutos e uma vez só.
A resposta para quem pediu é sempre a mesma, exista a conta ou não (não revela e-mails).
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from focuss.dados.modelos import TokenRedefinicao, Usuario
from focuss.servicos import sessoes
from focuss.servicos.contas import ErroCadastro, gerar_hash, normalizar_email, validar_senha

VALIDADE = timedelta(minutes=30)
INTERVALO_MINIMO = timedelta(minutes=1)  # evita encher a caixa do aluno com e-mails
TOKEN_INVALIDO = "Link inválido ou expirado. Peça um novo em 'Esqueci minha senha'."


def pedir_redefinicao(
    sessao: Session, email: str, agora: datetime
) -> tuple[Usuario, str] | None:
    """Cria um token e devolve (usuário, token em texto) para enviar por e-mail.

    Devolve None se o e-mail não tem conta ou se já houve um pedido há menos de 1 minuto.
    """
    usuario = sessao.scalar(select(Usuario).where(Usuario.email == normalizar_email(email)))
    if usuario is None:
        return None
    ultimo = max((_com_fuso(t.criado_em) for t in usuario.tokens_redefinicao), default=None)
    if ultimo is not None and agora - ultimo < INTERVALO_MINIMO:
        return None
    token = secrets.token_urlsafe(32)
    usuario.tokens_redefinicao.append(
        TokenRedefinicao(token_hash=_hash(token), criado_em=agora, expira_em=agora + VALIDADE)
    )
    sessao.flush()
    return usuario, token


def redefinir_senha(sessao: Session, token: str, nova_senha: str, agora: datetime) -> Usuario:
    """Troca a senha se o token vale. Depois disso, nenhum link antigo funciona mais."""
    registro = sessao.scalar(
        select(TokenRedefinicao).where(TokenRedefinicao.token_hash == _hash(token))
    )
    if registro is None or registro.usado_em is not None or agora >= _com_fuso(registro.expira_em):
        raise ErroCadastro(TOKEN_INVALIDO)
    validar_senha(nova_senha)
    usuario = registro.usuario
    usuario.senha_hash = gerar_hash(nova_senha)
    for t in usuario.tokens_redefinicao:
        if t.usado_em is None:
            t.usado_em = agora
    sessoes.encerrar_todas(sessao, usuario)  # quem tinha entrado com a senha antiga sai
    sessao.flush()
    return usuario


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _com_fuso(momento: datetime) -> datetime:
    # O SQLite devolve datas sem fuso; gravamos sempre em UTC.
    return momento if momento.tzinfo else momento.replace(tzinfo=UTC)
