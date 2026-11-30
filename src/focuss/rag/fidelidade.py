"""Checagem determinística de fidelidade: a resposta do cartão precisa estar no trecho.

O LLM recebe só os trechos, mas pode inventar. Aqui conferimos, sem LLM, se as
palavras importantes da resposta aparecem no trecho de origem.
"""

from __future__ import annotations

import re
import unicodedata

MINIMO_COBERTURA = 0.6  # fração das palavras importantes da resposta presentes no trecho
_RADICAL = 5  # compara só o começo da palavra: "mitocondrias" ~ "mitocondria"

_PALAVRAS_VAZIAS = frozenset(
    """
    para pela pelo pelas pelos como mais menos quando onde qual quais quem cujo cuja
    esse essa esses essas este esta estes estas isso isto aquele aquela aquilo
    entre sobre depois antes ainda tambem muito muita muitos muitas pode podem
    seja sejam sendo sido seus suas dele dela deles delas nossa nosso outro outra
    outros outras mesmo mesma cada todo toda todos todas apenas sempre nunca
    tem tinha forma meio partir atraves dentro fora parte assim porque pois entao
    que nao com por uma uns dos das nos nas sao foi ser seu sua ele ela mas sem
    pra num ate tao bem sim ja vez aos the and
    """.split()
)


def palavras_importantes(texto: str) -> set[str]:
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return {
        p[:_RADICAL]
        for p in re.findall(r"[a-z0-9]+", sem_acento)
        if (len(p) >= 3 or p.isdigit()) and p not in _PALAVRAS_VAZIAS  # 3: siglas (ATP, DNA)
    }


def cobertura(resposta: str, trecho: str) -> float:
    da_resposta = palavras_importantes(resposta)
    if not da_resposta:
        return 0.0
    return len(da_resposta & palavras_importantes(trecho)) / len(da_resposta)


def resposta_fiel(resposta: str, trecho: str, minimo: float = MINIMO_COBERTURA) -> bool:
    return cobertura(resposta, trecho) >= minimo
