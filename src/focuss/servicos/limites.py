"""Limites de uso: freiam adivinhação de senha e uso abusivo da IA, do disco e do processador.

Ficam na memória do processo. Serve porque a API roda em um processo só (o banco é SQLite);
com várias instâncias, os contadores teriam de ir para o banco ou para um Redis.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from threading import Lock

MAXIMO_CHAVES = 10_000  # acima disto, limpa as vencidas (não deixa a memória crescer)


class Limite:
    """No máximo `maximo` registros por chave (conta, endereço...) dentro da janela."""

    def __init__(self, maximo: int, janela: timedelta) -> None:
        self.maximo = maximo
        self.janela = janela
        self._registros: dict[str, list[datetime]] = {}
        self._trava = Lock()  # as rotas rodam em várias threads

    def estourou(self, chave: str, agora: datetime) -> bool:
        with self._trava:
            return len(self._recentes(chave, agora)) >= self.maximo

    def registrar(self, chave: str, agora: datetime) -> None:
        with self._trava:
            self._somar(chave, agora)

    def permitir(self, chave: str, agora: datetime) -> bool:
        """Confere e registra de uma vez só (dois pedidos juntos não furam o limite)."""
        with self._trava:
            if len(self._recentes(chave, agora)) >= self.maximo:
                return False
            self._somar(chave, agora)
            return True

    def limpar(self, chave: str) -> None:
        with self._trava:
            self._registros.pop(chave, None)

    def _somar(self, chave: str, agora: datetime) -> None:
        if len(self._registros) >= MAXIMO_CHAVES:
            for antiga in list(self._registros):
                self._recentes(antiga, agora)
        self._registros[chave] = [*self._recentes(chave, agora), agora]

    def _recentes(self, chave: str, agora: datetime) -> list[datetime]:
        recentes = [t for t in self._registros.get(chave, []) if agora - t < self.janela]
        if recentes:
            self._registros[chave] = recentes
        else:
            self._registros.pop(chave, None)
        return recentes


class Ocupado(Exception):
    """Todas as vagas em uso, ou esta conta já está usando a dela."""


class Vagas:
    """Trabalhos pesados ao mesmo tempo: `total` no servidor e um por conta."""

    def __init__(self, total: int) -> None:
        self.total = total
        self._em_uso: set[int] = set()
        self._trava = Lock()

    @contextmanager
    def ocupar(self, conta: int) -> Iterator[None]:
        with self._trava:
            if conta in self._em_uso or len(self._em_uso) >= self.total:
                raise Ocupado
            self._em_uso.add(conta)
        try:
            yield
        finally:
            with self._trava:
                self._em_uso.discard(conta)


class Limites:
    """Todos os limites do Focuss. Folgados para uma turma inteira atrás do mesmo Wi-Fi."""

    def __init__(self) -> None:
        minutos, hora = timedelta(minutes=5), timedelta(hours=1)
        self.senha_errada = Limite(10, minutos)  # por e-mail + endereço
        self.senha_errada_no_endereco = Limite(100, minutos)
        self.cadastro = Limite(60, hora)  # por endereço
        self.email_repetido = Limite(20, hora)  # idem: freia quem procura e-mails cadastrados
        self.esqueci = Limite(30, hora)  # por endereço
        self.envio = Limite(20, hora)  # por conta, como os de baixo
        self.geracao = Limite(30, hora)
        self.busca = Limite(60, minutos)
        self.vagas_pdf = Vagas(2)
        self.vagas_ia = Vagas(8)  # a IA atende um por vez: 8 na fila já são ~2 min de espera
