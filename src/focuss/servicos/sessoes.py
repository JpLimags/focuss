"""Sessões de login guardadas no servidor, para poderem ser canceladas.

O cookie leva só um código aleatório; aqui fica o hash dele. Sair apaga a sessão, trocar a
senha apaga todas, e excluir a conta apaga junto. O cookie nunca leva o id do usuário: o
SQLite reaproveita ids de contas excluídas, e um cookie antigo abriria a conta de outra pessoa.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from focuss.dados.modelos import SessaoLogin, Usuario

VALIDADE = timedelta(days=14)


def abrir(sessao: Session, usuario: Usuario, agora: datetime) -> str:
    """Cria a sessão e devolve o código que vai no cookie."""
    sessao.execute(delete(SessaoLogin).where(SessaoLogin.expira_em <= agora))
    codigo = secrets.token_urlsafe(32)
    sessao.add(
        SessaoLogin(usuario_id=usuario.id, codigo_hash=_hash(codigo), expira_em=agora + VALIDADE)
    )
    sessao.flush()
    return codigo


def usuario_da_sessao(sessao: Session, codigo: str, agora: datetime) -> Usuario | None:
    return sessao.scalar(
        select(Usuario)
        .join(SessaoLogin)
        .where(SessaoLogin.codigo_hash == _hash(codigo), SessaoLogin.expira_em > agora)
    )


def encerrar(sessao: Session, codigo: str) -> None:
    sessao.execute(delete(SessaoLogin).where(SessaoLogin.codigo_hash == _hash(codigo)))


def encerrar_todas(sessao: Session, usuario: Usuario) -> None:
    sessao.execute(delete(SessaoLogin).where(SessaoLogin.usuario_id == usuario.id))


def _hash(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()
