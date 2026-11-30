"""Regras da sessão de estudo (RF19-21). Determinísticas, sem LLM.

Sessões curtas ajudam quem tem TDAH: sugerimos pausa por quantidade de cartões ou
por tempo, o que vier primeiro. A sugestão nunca bloqueia: o aluno decide.
"""

from __future__ import annotations

from dataclasses import dataclass

from focuss.core.sm2 import Botao

CARTOES_ATE_PAUSA = 15
MINUTOS_ATE_PAUSA = 20
LIMITE_CARTOES_SESSAO = 30  # cartões vencidos além disso ficam para a próxima sessão


def deve_sugerir_pausa(cartoes_respondidos: int, minutos: float) -> bool:
    if cartoes_respondidos <= 0:
        return False
    return cartoes_respondidos % CARTOES_ATE_PAUSA == 0 or minutos >= MINUTOS_ATE_PAUSA


@dataclass(frozen=True)
class Resumo:
    respondidos: int
    acertos: int  # Bom ou Fácil
    xp_ganho: int
    minutos: int
    restantes: int
    sugerir_pausa: bool

    @property
    def mensagem(self) -> str:
        if self.respondidos == 0:
            return "Nenhum cartão respondido ainda. Quando quiser, é só começar."
        if self.restantes == 0:
            return "Você revisou tudo o que estava agendado para hoje. Mandou bem!"
        if self.sugerir_pausa:
            return "Bom trabalho! Que tal uma pausa de 5 minutos antes de continuar?"
        return "Bom ritmo! Você pode continuar ou parar por aqui, o progresso está salvo."


def resumir(botoes: list[Botao], xp_ganho: int, minutos: float, restantes: int) -> Resumo:
    return Resumo(
        respondidos=len(botoes),
        acertos=sum(b in (Botao.BOM, Botao.FACIL) for b in botoes),
        xp_ganho=xp_ganho,
        minutos=int(minutos),
        restantes=restantes,
        sugerir_pausa=deve_sugerir_pausa(len(botoes), minutos),
    )
