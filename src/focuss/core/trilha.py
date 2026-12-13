"""Trilha de conhecimento: regras determinísticas (divisão em etapas, correção, XP).

O material vira uma sequência de etapas, na ordem do PDF. Cada etapa tem itens que o
aluno responde de verdade (múltipla escolha, verdadeiro ou falso, completar lacuna) e
o sistema corrige sozinho. Acertar pelo menos 70% conclui a etapa e libera a próxima.
"""

from __future__ import annotations

import enum
import math
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

MAXIMO_ETAPAS = 10
TRECHOS_MINIMOS_POR_ETAPA = 3
ITENS_MINIMOS_PARA_JOGAR = 3
NOTA_PARA_PASSAR = 0.7
XP_POR_ACERTO = 5
XP_BONUS_ETAPA = 20
SEMELHANCA_LACUNA = 0.85  # tolera um errinho de digitação em termos mais longos
LACUNA = "___"


class TipoItem(enum.Enum):
    MULTIPLA = "multipla"
    VERDADEIRO_FALSO = "vf"
    LACUNA = "lacuna"


@dataclass(frozen=True)
class FaixaEtapa:
    """Trechos (por posição na lista recebida) que formam uma etapa."""

    inicio: int
    fim: int  # exclusivo


def dividir_em_etapas(total_trechos: int) -> list[FaixaEtapa]:
    """Divide os trechos, na ordem do material, em até MAXIMO_ETAPAS etapas parecidas.

    Cada etapa tem pelo menos TRECHOS_MINIMOS_POR_ETAPA trechos (menos só se o material
    inteiro for menor que isso, e então vira uma etapa só).
    """
    if total_trechos <= 0:
        return []
    quantas = min(MAXIMO_ETAPAS, max(1, total_trechos // TRECHOS_MINIMOS_POR_ETAPA))
    tamanho = total_trechos / quantas
    limites = [round(i * tamanho) for i in range(quantas + 1)]
    return [FaixaEtapa(limites[i], limites[i + 1]) for i in range(quantas)]


def titulo_da_etapa(numero: int, pagina_inicio: int, pagina_fim: int) -> str:
    paginas = (
        f"página {pagina_inicio}"
        if pagina_inicio == pagina_fim
        else f"páginas {pagina_inicio} a {pagina_fim}"
    )
    return f"Etapa {numero} · {paginas}"


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento, sem pontuação e com espaços simples."""
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", sem_acento))


def corrigir(tipo: TipoItem, gabarito: str, resposta: str) -> bool:
    """True se a resposta do aluno está certa.

    Múltipla escolha: gabarito e resposta são o índice da alternativa ("0" a "3").
    Verdadeiro ou falso: "V" ou "F". Lacuna: o termo, sem ligar para acento, maiúscula
    ou pontuação, e aceitando um pequeno erro de digitação em termos longos.
    """
    resposta = resposta.strip()
    if tipo is TipoItem.LACUNA:
        return _lacuna_certa(gabarito, resposta)
    return resposta.upper() == gabarito.upper()


def _lacuna_certa(gabarito: str, resposta: str) -> bool:
    certo, dado = normalizar(gabarito), normalizar(resposta)
    if not dado:
        return False
    if certo == dado:
        return True
    if len(certo) < 6:  # termos curtos (siglas, números) precisam ser exatos
        return False
    return SequenceMatcher(None, certo, dado).ratio() >= SEMELHANCA_LACUNA


def passou(acertos: int, total: int) -> bool:
    return total > 0 and acertos / total >= NOTA_PARA_PASSAR


def acertos_para_passar(total: int) -> int:
    return math.ceil(total * NOTA_PARA_PASSAR - 1e-9)


def xp_da_tentativa(acertos: int, total: int, ja_concluida: bool) -> int:
    """XP só na primeira vez que a etapa é concluída (anti-farm, RF35).

    Refazer uma etapa serve para treinar, mas não dá XP de novo; tentar e não passar
    também não dá XP (o aluno pode tentar quantas vezes quiser).
    """
    if ja_concluida or not passou(acertos, total):
        return 0
    return acertos * XP_POR_ACERTO + XP_BONUS_ETAPA


def etapa_liberada(ordem: int, concluidas: set[int]) -> bool:
    """A primeira etapa está sempre aberta; as outras, quando a anterior foi concluída."""
    return ordem == 0 or (ordem - 1) in concluidas
