"""Geração dos itens da trilha (múltipla escolha, verdadeiro ou falso, lacuna) com o LLM.

Mesma ideia dos flashcards (rag/geracao.py): o LLM só vê os trechos da etapa, e cada
item devolvido passa por checagens determinísticas. O que não passar é descartado.

- Múltipla escolha: 4 alternativas diferentes; a correta precisa estar no trecho.
- Verdadeiro ou falso: afirmação verdadeira precisa estar no trecho; a falsa precisa
  pelo menos falar do mesmo assunto.
- Lacuna: o termo que falta precisa aparecer no trecho, e a frase completa também.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from focuss.core.trilha import LACUNA, TipoItem, normalizar
from focuss.rag.fidelidade import cobertura, resposta_fiel
from focuss.rag.geracao import (
    ClienteLLM,
    ErroGeracao,
    TrechoParaGerar,
    como_id,
    interpretar,
)
from focuss.rag.qualidade import sem_barra_perdida

MAXIMO_ENUNCIADO = 300
MAXIMO_ALTERNATIVA = 150
MAXIMO_PALAVRAS_LACUNA = 4
COBERTURA_FALSA = 0.4  # afirmação falsa: ainda precisa falar do assunto do trecho
_SUBLINHADOS = re.compile(r"_{3,}")

SISTEMA = """Você cria exercícios de estudo em português do Brasil para estudantes com TDAH.

Regras obrigatórias:
1. Use SOMENTE as informações dos trechos fornecidos. Não use conhecimento externo.
2. Cada item cobre UMA ideia importante: definições, diferenças, causas, regras, passos.
   Ignore sumário, índice, títulos e enunciados de exercícios.
3. Misture os três tipos de item:
   - "multipla": pergunta com exatamente 4 alternativas curtas; só uma correta.
     As erradas devem ser plausíveis e do mesmo assunto, nunca absurdas.
     Não use "todas as anteriores" nem "nenhuma das anteriores".
   - "vf": uma afirmação para o aluno julgar. Faça algumas verdadeiras (copiando a ideia
     do trecho) e algumas falsas (trocando UM detalhe importante do trecho).
   - "lacuna": uma frase do trecho com UM termo-chave trocado por ___ (três sublinhados).
     A resposta é o termo exato do trecho, com 1 a 3 palavras.
4. Cada item se entende sozinho: diga o assunto. Nada de "o texto" ou "o trecho".
5. Indique em "trecho" o número do trecho de onde o item foi tirado.

Responda APENAS com JSON neste formato, sem texto antes ou depois:
{"itens": [
 {"tipo": "multipla", "trecho": 7, "enunciado": "O que caracteriza um circuito combinacional?",
  "alternativas": ["As saídas dependem só das entradas atuais", "Ele guarda o estado anterior",
                   "Ele precisa de um sinal de relógio", "As saídas nunca mudam"], "correta": 0},
 {"tipo": "vf", "trecho": 7, "afirmacao": "Um circuito combinacional não tem memória.",
  "verdadeiro": true},
 {"tipo": "lacuna", "trecho": 7, "frase": "Em um circuito ___, as saídas dependem só das entradas.",
  "resposta": "combinacional"}
]}"""


@dataclass(frozen=True)
class ItemGerado:
    trecho_id: int
    tipo: TipoItem
    enunciado: str
    gabarito: str  # índice da correta ("0" a "3"), "V"/"F" ou o termo da lacuna
    alternativas: list[str] | None = None


@dataclass(frozen=True)
class ResultadoItens:
    itens: list[ItemGerado]
    descartados: int


def montar_pedido(trechos: list[TrechoParaGerar], quantidade: int) -> str:
    blocos = "\n\n".join(f"[T{t.id}]\n{t.texto}" for t in trechos)
    return (
        f"Crie até {quantidade} itens, misturando os três tipos, "
        f"a partir destes trechos:\n\n{blocos}"
    )


def gerar_itens(
    cliente: ClienteLLM,
    trechos: list[TrechoParaGerar],
    quantidade: int,
    sorteio: random.Random | None = None,
) -> ResultadoItens:
    if not trechos:
        return ResultadoItens([], 0)
    pedido = montar_pedido(trechos, quantidade)
    try:
        brutos = interpretar(cliente.completar(SISTEMA, pedido), "itens")
    except ErroGeracao:
        brutos = interpretar(cliente.completar(SISTEMA, pedido), "itens")
    return filtrar(brutos, {t.id: t.texto for t in trechos}, quantidade, sorteio)


def filtrar(
    brutos: list[dict],
    textos_por_trecho: dict[int, str],
    quantidade: int,
    sorteio: random.Random | None = None,
) -> ResultadoItens:
    """Descartados = recusados pelas checagens ou repetidos. Itens válidos que passam da
    quantidade pedida só não entram (não são "descartados por não seguir o material")."""
    sorteio = sorteio or random.Random()
    aceitos: list[ItemGerado] = []
    vistos: set[str] = set()
    descartados = 0
    for bruto in brutos:
        if len(aceitos) >= quantidade:
            break
        item = validar(bruto, textos_por_trecho)
        chave = normalizar(item.enunciado) if item else ""
        if item is None or chave in vistos:
            descartados += 1
            continue
        vistos.add(chave)
        aceitos.append(embaralhar(item, sorteio))
    return ResultadoItens(aceitos, descartados)


def validar(bruto: dict, textos_por_trecho: dict[int, str]) -> ItemGerado | None:
    trecho_id = como_id(bruto.get("trecho"))
    if trecho_id not in textos_por_trecho:
        return None
    trecho = textos_por_trecho[trecho_id]
    tipo = str(bruto.get("tipo") or "").strip().lower()
    if tipo == "multipla":
        return _multipla(bruto, trecho_id, trecho)
    if tipo in ("vf", "verdadeiro_falso", "verdadeiro ou falso"):
        return _verdadeiro_falso(bruto, trecho_id, trecho)
    if tipo == "lacuna":
        return _lacuna(bruto, trecho_id, trecho)
    return None


def embaralhar(item: ItemGerado, sorteio: random.Random) -> ItemGerado:
    """O LLM costuma pôr a correta na primeira posição: sorteamos a ordem."""
    if item.tipo is not TipoItem.MULTIPLA or not item.alternativas:
        return item
    ordem = list(range(len(item.alternativas)))
    sorteio.shuffle(ordem)
    correta = int(item.gabarito)
    return ItemGerado(
        trecho_id=item.trecho_id,
        tipo=item.tipo,
        enunciado=item.enunciado,
        gabarito=str(ordem.index(correta)),
        alternativas=[item.alternativas[i] for i in ordem],
    )


def _multipla(bruto: dict, trecho_id: int, trecho: str) -> ItemGerado | None:
    enunciado = _texto(bruto.get("enunciado") or bruto.get("pergunta"))
    alternativas = bruto.get("alternativas")
    correta = bruto.get("correta")
    if not _enunciado_ok(enunciado) or not isinstance(alternativas, list):
        return None
    alternativas = [_texto(a) for a in alternativas]
    if len(alternativas) != 4 or not all(0 < len(a) <= MAXIMO_ALTERNATIVA for a in alternativas):
        return None
    if len({normalizar(a) for a in alternativas}) != 4:
        return None
    if isinstance(correta, bool) or not isinstance(correta, int) or not 0 <= correta < 4:
        return None
    if any(_generica(a) for a in alternativas):
        return None
    if not sem_barra_perdida(" ".join([enunciado, *alternativas])):
        return None
    if not resposta_fiel(alternativas[correta], trecho):
        return None
    return ItemGerado(trecho_id, TipoItem.MULTIPLA, enunciado, str(correta), alternativas)


def _verdadeiro_falso(bruto: dict, trecho_id: int, trecho: str) -> ItemGerado | None:
    afirmacao = _texto(bruto.get("afirmacao") or bruto.get("enunciado"))
    verdadeiro = bruto.get("verdadeiro")
    if not _enunciado_ok(afirmacao) or not isinstance(verdadeiro, bool):
        return None
    if not sem_barra_perdida(afirmacao):
        return None
    if verdadeiro and not resposta_fiel(afirmacao, trecho):
        return None
    if not verdadeiro and cobertura(afirmacao, trecho) < COBERTURA_FALSA:
        return None
    return ItemGerado(trecho_id, TipoItem.VERDADEIRO_FALSO, afirmacao, "V" if verdadeiro else "F")


def _lacuna(bruto: dict, trecho_id: int, trecho: str) -> ItemGerado | None:
    frase = _SUBLINHADOS.sub(LACUNA, _texto(bruto.get("frase") or bruto.get("enunciado")))
    resposta = _texto(bruto.get("resposta")).strip(" .,;:")
    if not _enunciado_ok(frase) or frase.count(LACUNA) != 1:
        return None
    if not resposta or len(resposta.split()) > MAXIMO_PALAVRAS_LACUNA:
        return None
    if f" {normalizar(resposta)} " not in f" {normalizar(trecho)} ":
        return None  # o termo precisa existir no material, palavra por palavra
    completa = frase.replace(LACUNA, resposta)
    if not sem_barra_perdida(completa) or not resposta_fiel(completa, trecho):
        return None
    return ItemGerado(trecho_id, TipoItem.LACUNA, frase, resposta)


def _texto(valor) -> str:
    return " ".join(str(valor or "").split())


def _enunciado_ok(texto: str) -> bool:
    return 0 < len(texto) <= MAXIMO_ENUNCIADO


def _generica(alternativa: str) -> bool:
    n = normalizar(alternativa)
    return n.startswith(("todas as", "nenhuma das", "todas acima", "nenhuma acima"))
