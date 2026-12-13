"""Conexão com o banco. SQLite no desenvolvimento; a URL pode vir de FOCUSS_DB_URL."""

from __future__ import annotations

import os

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

URL_PADRAO = "sqlite:///data/focuss.db"


class Base(DeclarativeBase):
    pass


def criar_engine(url: str | None = None) -> Engine:
    url = url or os.environ.get("FOCUSS_DB_URL", URL_PADRAO)
    if url in ("sqlite://", "sqlite:///:memory:"):
        # Banco em memória (testes): uma única conexão compartilhada entre threads.
        engine = create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    else:
        if url.startswith("sqlite:///"):
            pasta = os.path.dirname(url.removeprefix("sqlite:///"))
            os.makedirs(pasta or ".", exist_ok=True)
        # No SQLite, quem chega com o banco ocupado espera até 15 s em vez de falhar logo.
        espera = {"timeout": 15} if url.startswith("sqlite") else {}
        engine = create_engine(url, connect_args=espera)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _ativar_chaves_estrangeiras)
    return engine


def _ativar_chaves_estrangeiras(conexao, _registro) -> None:
    # Sem isto o SQLite ignora ON DELETE CASCADE (necessário para excluir conta, RF03).
    cursor = conexao.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def criar_tabelas(engine: Engine) -> None:
    from focuss.dados import modelos  # noqa: F401  (registra as classes no Base)

    Base.metadata.create_all(engine)
    _adicionar_colunas_novas(engine)


def _adicionar_colunas_novas(engine: Engine) -> None:
    """Migração mínima: create_all não altera tabelas que já existem.

    Acrescenta colunas novas que aceitam nulo (ex.: PerfilJogador.descanso_usado_em) em
    bancos criados por versões anteriores. Mudanças maiores exigiriam o Alembic.
    """
    inspetor = inspect(engine)
    with engine.begin() as conexao:
        for tabela in Base.metadata.sorted_tables:
            if not inspetor.has_table(tabela.name):
                continue
            existentes = {c["name"] for c in inspetor.get_columns(tabela.name)}
            for coluna in tabela.columns:
                if coluna.name in existentes or not coluna.nullable:
                    continue
                tipo = coluna.type.compile(dialect=engine.dialect)
                conexao.execute(
                    text(f'ALTER TABLE "{tabela.name}" ADD COLUMN "{coluna.name}" {tipo}')
                )


def fabrica_de_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
