"""Caso de uso: cadastro e login (RF01). Senha guardada só como hash bcrypt."""

from __future__ import annotations

import re

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from focuss.dados.modelos import PerfilJogador, Usuario

NOME_MAXIMO = 80
EMAIL_MAXIMO = 254
SENHA_MINIMA = 8
SENHA_MAXIMA_BYTES = 72  # limite do bcrypt
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Hash usado quando o e-mail não existe, para o login levar o mesmo tempo nos dois casos.
_HASH_FICTICIO = bcrypt.hashpw(b"senha-ficticia", bcrypt.gensalt()).decode()


class ErroCadastro(Exception):
    """Erro com mensagem pronta para mostrar ao aluno."""


class EmailJaCadastrado(ErroCadastro):
    pass


def cadastrar(sessao: Session, nome: str, email: str, senha: str) -> Usuario:
    nome, email = " ".join(nome.split()), normalizar_email(email)
    if not nome:
        raise ErroCadastro("Informe seu nome.")
    if len(nome) > NOME_MAXIMO or not nome.isprintable():
        raise ErroCadastro(f"Use um nome com até {NOME_MAXIMO} caracteres.")
    if len(email) > EMAIL_MAXIMO or not _EMAIL.fullmatch(email):
        raise ErroCadastro("E-mail inválido.")
    validar_senha(senha)
    if sessao.scalar(select(Usuario.id).where(Usuario.email == email)) is not None:
        raise EmailJaCadastrado("Já existe uma conta com este e-mail.")

    usuario = Usuario(nome=nome, email=email, senha_hash=gerar_hash(senha))
    usuario.perfil = PerfilJogador(xp_total=0, sequencia=0)
    sessao.add(usuario)
    sessao.flush()
    return usuario


def autenticar(sessao: Session, email: str, senha: str) -> Usuario | None:
    """Devolve o usuário se e-mail e senha conferem; None caso contrário."""
    usuario = sessao.scalar(select(Usuario).where(Usuario.email == normalizar_email(email)))
    hash_salvo = usuario.senha_hash if usuario else _HASH_FICTICIO
    senha_ok = _conferir(senha, hash_salvo)
    return usuario if usuario and senha_ok else None


def definir_modo_foco(usuario: Usuario, ligado: bool) -> Usuario:
    """Modo foco (RF34): só muda a apresentação; XP e agenda seguem iguais."""
    usuario.modo_foco = ligado
    return usuario


def excluir_conta(sessao: Session, usuario: Usuario, senha: str) -> list[int]:
    """Apaga a conta e tudo dela (RF03). Pede a senha de novo para confirmar.

    Devolve os ids dos documentos apagados: quem chama remove os índices vetoriais.
    """
    if not _conferir(senha, usuario.senha_hash):
        raise ErroCadastro("Senha incorreta. A conta não foi excluída.")
    documentos = [d.id for d in usuario.documentos]
    sessao.delete(usuario)
    sessao.flush()
    return documentos


def normalizar_email(email: str) -> str:
    return email.strip().lower()


def validar_senha(senha: str) -> None:
    if len(senha) < SENHA_MINIMA:
        raise ErroCadastro(f"A senha precisa ter pelo menos {SENHA_MINIMA} caracteres.")
    if len(senha.encode()) > SENHA_MAXIMA_BYTES:
        raise ErroCadastro("A senha é longa demais.")


def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def _conferir(senha: str, hash_salvo: str) -> bool:
    dados = senha.encode()
    if len(dados) > SENHA_MAXIMA_BYTES:
        return False
    return bcrypt.checkpw(dados, hash_salvo.encode())
