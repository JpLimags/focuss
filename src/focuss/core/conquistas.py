"""Conquistas (RF32): regras determinísticas, concedidas uma única vez por aluno."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Estatisticas:
    documentos: int
    cartoes_aprovados: int
    cartoes_dominados: int
    revisoes: int  # só revisões que contaram (cartão vencido)
    sequencia: int
    nivel: int
    etapas_concluidas: int = 0  # etapas da trilha de conhecimento


@dataclass(frozen=True)
class Conquista:
    codigo: str
    titulo: str
    descricao: str
    campo: str  # atributo de Estatisticas comparado com a meta
    meta: int


CONQUISTAS = (
    Conquista("primeiro_material", "Primeiro material", "Envie seu primeiro PDF.", "documentos", 1),
    Conquista(
        "primeiros_cartoes", "Mãos à obra", "Aprove 5 cartões.", "cartoes_aprovados", 5
    ),
    Conquista("primeira_revisao", "Primeiro passo", "Faça sua primeira revisão.", "revisoes", 1),
    Conquista("revisoes_50", "Constância", "Faça 50 revisões.", "revisoes", 50),
    Conquista("sequencia_3", "Três dias seguidos", "Estude 3 dias seguidos.", "sequencia", 3),
    Conquista("sequencia_7", "Uma semana inteira", "Estude 7 dias seguidos.", "sequencia", 7),
    Conquista("nivel_5", "Nível 5", "Chegue ao nível 5.", "nivel", 5),
    Conquista(
        "dominados_10", "Memória firme", "Domine 10 cartões.", "cartoes_dominados", 10
    ),
    Conquista(
        "primeira_etapa", "Pé na trilha", "Conclua uma etapa da trilha.", "etapas_concluidas", 1
    ),
    Conquista(
        "etapas_5", "Desbravador", "Conclua 5 etapas da trilha.", "etapas_concluidas", 5
    ),
)
POR_CODIGO = {c.codigo: c for c in CONQUISTAS}


def atingidas(estatisticas: Estatisticas) -> list[Conquista]:
    return [c for c in CONQUISTAS if getattr(estatisticas, c.campo) >= c.meta]


def novas(estatisticas: Estatisticas, ja_concedidas: set[str]) -> list[Conquista]:
    """Conquistas atingidas que o aluno ainda não tem."""
    return [c for c in atingidas(estatisticas) if c.codigo not in ja_concedidas]
