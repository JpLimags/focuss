"""Regras determinísticas de qualidade dos cartões gerados (sem LLM).

Complementam a fidelidade (rag/fidelidade.py): um cartão pode ser fiel ao trecho e ainda
assim ser ruim para estudar. Aqui ficam três filtros:

- trechos que não servem para gerar cartões (sumário, índice, trechos curtos demais);
- perguntas ruins (sim/não, várias perguntas em uma, sem palavra interrogativa);
- limpeza da resposta (o LLM às vezes cola "Trecho: 9" ou "[T9]" no fim).
"""

from __future__ import annotations

import re
import unicodedata

MINIMO_CARACTERES_TRECHO = 20  # só barra trechos quase vazios

# Pontilhado de sumário: ". . . . ." ou "....." (4 ou mais pontos seguidos).
PONTILHADO = re.compile(r"(?:\.\s?){4,}")
_NUMERO_DE_SECAO = re.compile(r"(?<![\d.])\d+(?:\.\d+)+(?![\d.])")  # 1.1, 2.3.4
_TITULO_DE_SUMARIO = re.compile(r"\b(sumario|indice|conteudo)\b")
_TITULO_DE_EXERCICIOS = re.compile(r"\b(gabarito|exercicios|respostas dos exercicios)\b")
_ITEM_NUMERADO = re.compile(r"(?:^|\s)\d{1,2}\.\s")  # "1. ", " 12. "
_TERMO_REPETIDO = re.compile(r"\b([A-Z]{1,4})\s*[+,·]\s*\1\b")  # "ABC + ABC", "C + C"

# Começos de pergunta aceitos: interrogativas e comandos de estudo.
_COMECOS = (
    "qual", "quais", "o que", "que ", "como", "por que", "porque", "para que", "quando",
    "onde", "quem", "quanto", "quantos", "quantas", "em que", "de que", "a que", "com que",
    "explique", "defina", "descreva", "cite", "diferencie", "compare", "de um exemplo",
    "de exemplo", "liste", "enumere", "indique", "justifique",
)
_REFERENCIA_AO_TRECHO = re.compile(
    r"\s*(?:\[\s*T\s*\d+\s*\]|\(?\s*(?:trecho|fonte)\s*[:#]?\s*T?\d+\s*\)?)\s*\.?\s*$",
    re.IGNORECASE,
)


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def trecho_util(texto: str) -> bool:
    """False para trechos que viram cartões ruins: sumário, índice ou quase vazios."""
    if len(texto.strip()) < MINIMO_CARACTERES_TRECHO:
        return False
    if len(PONTILHADO.findall(texto)) >= 2:
        return False
    normalizado = _normalizar(texto)
    secoes = len(_NUMERO_DE_SECAO.findall(texto))
    if secoes >= 4 and _TITULO_DE_SUMARIO.search(normalizado):
        return False
    # Gabarito: respostas soltas, sem o enunciado. Exercícios: só quando o trecho começa
    # pela lista (um trecho de conteúdo que termina no título "Exercícios" continua valendo).
    itens = len(_ITEM_NUMERADO.findall(texto))
    if itens >= 3 and "gabarito" in normalizado:
        return False
    if itens >= 3 and _TITULO_DE_EXERCICIOS.search(normalizado[:60]):
        return False
    return True


def sem_barra_perdida(texto: str) -> bool:
    """False quando o texto parece ter perdido barras de negação na extração do PDF.

    As barras costumam ser desenhadas como linhas, não como texto: "A̅BC + ABC" vira
    "ABC + ABC". Um termo repetido numa expressão deixa o cartão ambíguo.
    """
    return _TERMO_REPETIDO.search(texto) is None


def pergunta_valida(pergunta: str) -> bool:
    """Uma pergunta aberta só: começa com interrogativa ou comando de estudo."""
    p = _normalizar(pergunta).strip(" ¿\"'“”")
    if p.count("?") > 1:
        return False
    return p.startswith(_COMECOS)


def resposta_valida(resposta: str) -> bool:
    """Recusa respostas de sim/não: o cartão deve exigir lembrar um conteúdo."""
    primeira = _normalizar(resposta).split(maxsplit=1)
    return bool(primeira) and primeira[0].strip(".,;!") not in ("sim", "nao")


def limpar_resposta(resposta: str) -> str:
    """Tira referências ao trecho coladas no fim ("Trecho: 9", "[T9]") e espaços extras."""
    anterior = None
    while anterior != resposta:
        anterior = resposta
        resposta = _REFERENCIA_AO_TRECHO.sub("", resposta).strip()
    return " ".join(resposta.split())
