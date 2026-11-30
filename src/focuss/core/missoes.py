"""Missões diárias (RF31): até 3 por dia, opcionais e escolhidas por regra fixa.

Não precisam de tabela: o progresso é calculado a partir das respostas do dia.
Missões não dão XP extra, para não criar outro caminho de ganhar XP (anti-farm, RF35).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

MISSOES_POR_DIA = 3


@dataclass(frozen=True)
class Missao:
    codigo: str
    titulo: str
    tipo: str  # "revisar", "acertar" ou "zerar"
    meta: int


CATALOGO = (
    Missao("revisar_5", "Revise 5 cartões agendados", "revisar", 5),
    Missao("acertar_3", "Acerte 3 cartões (Bom ou Fácil)", "acertar", 3),
    Missao("zerar_fila", "Zere a fila de hoje", "zerar", 1),
    Missao("revisar_10", "Revise 10 cartões agendados", "revisar", 10),
    Missao("acertar_8", "Acerte 8 cartões (Bom ou Fácil)", "acertar", 8),
)


@dataclass(frozen=True)
class AndamentoDia:
    revisoes: int  # revisões que contaram hoje
    acertos: int  # dessas, Bom ou Fácil
    restantes: int  # cartões ainda vencidos hoje


def missoes_do_dia(hoje: date, usuario_id: int) -> list[Missao]:
    """Mesmas missões o dia todo; mudam de um dia para o outro e entre alunos."""
    inicio = (hoje.toordinal() + usuario_id) % len(CATALOGO)
    # Passo 2 num catálogo de tamanho ímpar nunca repete missão.
    return [CATALOGO[(inicio + 2 * i) % len(CATALOGO)] for i in range(MISSOES_POR_DIA)]


def progresso(missao: Missao, andamento: AndamentoDia) -> int:
    if missao.tipo == "revisar":
        valor = andamento.revisoes
    elif missao.tipo == "acertar":
        valor = andamento.acertos
    else:  # zerar: precisa ter revisado algo hoje e não sobrar nada
        valor = int(andamento.revisoes > 0 and andamento.restantes == 0)
    return min(valor, missao.meta)
