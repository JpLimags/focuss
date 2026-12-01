"""Geração de flashcards restrita aos trechos (RF08).

Fluxo: os trechos recuperados vão no prompt com um rótulo [T<id>]; o LLM devolve JSON;
cada cartão é validado (trecho existe, campos ok, resposta fiel ao trecho). O que não
passar é descartado, nunca corrigido "no chute".

O cliente fala o formato de chat da OpenAI, que Kimi (Moonshot), OpenRouter, Gemini,
Groq e Ollama também aceitam: trocar de provedor é só mudar URL, modelo e chave.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Protocol

import httpx

from focuss.rag.fidelidade import resposta_fiel
from focuss.rag.qualidade import (
    limpar_resposta,
    pergunta_valida,
    resposta_valida,
    sem_barra_perdida,
)

MAXIMO_PERGUNTA = 300
MAXIMO_RESPOSTA = 400

SISTEMA = """Você cria flashcards de estudo em português do Brasil para estudantes com TDAH.

Regras obrigatórias:
1. Use SOMENTE as informações dos trechos fornecidos. Não use conhecimento externo.
2. Cada cartão cobre UMA ideia só. Nunca junte várias perguntas em uma.
3. A pergunta é aberta e começa com Qual, O que, Como, Por que, Quando ou Explique.
   NUNCA faça pergunta de sim ou não.
4. A pergunta se entende sozinha: diga o assunto (ex.: "no mapa de Karnaugh",
   "em um circuito combinacional"). Nada de "isso", "ele" ou "o texto".
5. A resposta tem de 1 a 2 frases completas, que façam sentido sem a pergunta,
   usando as palavras do trecho. Não escreva o número do trecho na resposta.
6. Prefira o que vale a pena lembrar: definições, diferenças, causas, regras e passos
   de um procedimento. Ignore sumário, índice, títulos, enunciados de exercícios e
   avisos sobre notação.
7. Indique em "trecho" o número do trecho de onde a resposta foi tirada.
8. Se os trechos não tiverem conteúdo bom, crie menos cartões ou nenhum.

Exemplo de cartão BOM:
{"trecho": 7, "pergunta": "O que caracteriza um circuito combinacional?",
 "resposta": "Suas saídas dependem só da combinação atual das entradas; ele não tem memória."}
Exemplos RUINS (não faça): "A saída depende do estado anterior?" (sim/não);
"Qual é a notação para negação, OU, E e OU exclusivo?" (várias ideias juntas).

Responda APENAS com JSON neste formato, sem texto antes ou depois:
{"cartoes": [{"trecho": 12, "pergunta": "...", "resposta": "..."}]}"""


class ErroGeracao(Exception):
    """Erro com mensagem pronta para mostrar ao aluno."""


class ClienteLLM(Protocol):
    def completar(self, sistema: str, usuario: str) -> str: ...


@dataclass(frozen=True)
class TrechoParaGerar:
    id: int
    texto: str


@dataclass(frozen=True)
class CartaoGerado:
    trecho_id: int
    pergunta: str
    resposta: str


@dataclass(frozen=True)
class ResultadoGeracao:
    cartoes: list[CartaoGerado]
    descartados: int


class ClienteOpenAICompativel:
    def __init__(
        self,
        url_base: str,
        modelo: str,
        chave: str = "",
        tempo_limite: float = 180.0,  # modelo local de 8B no notebook leva de 40 a 120 s
        transporte: httpx.BaseTransport | None = None,
        raciocinio: str | None = None,
    ) -> None:
        self.modelo = modelo
        # "reasoning_effort" dos modelos que "pensam" antes de responder (qwen3 etc.).
        # "none" desliga: no qwen3:8b local a resposta sai ~2x mais rápida. Só é enviado
        # se configurado, porque nem todo provedor aceita o campo.
        self.raciocinio = raciocinio
        cabecalhos = {"Authorization": f"Bearer {chave}"} if chave else {}
        self._http = httpx.Client(
            base_url=url_base.rstrip("/") + "/",
            headers=cabecalhos,
            timeout=tempo_limite,
            transport=transporte,
        )

    def completar(self, sistema: str, usuario: str) -> str:
        corpo = {
            "model": self.modelo,
            "temperature": 0.2,  # baixa: queremos fidelidade, não criatividade
            "response_format": {"type": "json_object"},  # Ollama, Gemini e OpenRouter aceitam
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": usuario},
            ],
        }
        if self.raciocinio:
            corpo["reasoning_effort"] = self.raciocinio
        try:
            r = self._http.post("chat/completions", json=corpo)
        except httpx.HTTPError as erro:
            raise ErroGeracao("Não foi possível falar com o gerador de cartões.") from erro
        if r.status_code == 429:
            raise ErroGeracao("Limite de uso do gerador atingido. Tente de novo mais tarde.")
        if r.status_code >= 400:
            raise ErroGeracao(f"O gerador de cartões recusou o pedido (erro {r.status_code}).")
        try:
            return r.json()["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as erro:
            raise ErroGeracao("O gerador de cartões devolveu uma resposta inesperada.") from erro


def cliente_do_ambiente() -> ClienteOpenAICompativel | None:
    """Lê FOCUSS_LLM_URL, FOCUSS_LLM_MODELO e FOCUSS_LLM_CHAVE (ou do arquivo .env), além dos
    opcionais FOCUSS_LLM_TEMPO_LIMITE e FOCUSS_LLM_RACIOCINIO.

    Sem URL e modelo, o gerador fica desligado e o resto do sistema funciona normalmente.
    """
    url, modelo = os.environ.get("FOCUSS_LLM_URL"), os.environ.get("FOCUSS_LLM_MODELO")
    if not url or not modelo:
        return None
    tempo = float(os.environ.get("FOCUSS_LLM_TEMPO_LIMITE") or 180)
    return ClienteOpenAICompativel(
        url,
        modelo,
        os.environ.get("FOCUSS_LLM_CHAVE", ""),
        tempo,
        raciocinio=os.environ.get("FOCUSS_LLM_RACIOCINIO") or None,
    )


def montar_pedido(trechos: list[TrechoParaGerar], quantidade: int) -> str:
    blocos = "\n\n".join(f"[T{t.id}]\n{t.texto}" for t in trechos)
    return f"Crie até {quantidade} flashcards a partir destes trechos:\n\n{blocos}"


def gerar_cartoes(
    cliente: ClienteLLM, trechos: list[TrechoParaGerar], quantidade: int
) -> ResultadoGeracao:
    if not trechos:
        return ResultadoGeracao([], 0)
    pedido = montar_pedido(trechos, quantidade)
    bruto = cliente.completar(SISTEMA, pedido)  # erros de rede ou limite sobem direto
    try:
        brutos = interpretar(bruto)
    except ErroGeracao:
        # Modelos pequenos às vezes escapam do JSON; uma segunda tentativa costuma bastar.
        brutos = interpretar(cliente.completar(SISTEMA, pedido))
    return filtrar(brutos, {t.id: t.texto for t in trechos}, quantidade)


def interpretar(bruto: str, chave: str = "cartoes") -> list[dict]:
    """Extrai a lista do texto do LLM (em `chave`), tolerando ```json e texto em volta."""
    for candidato in _candidatos_json(bruto):
        try:
            dados = json.loads(candidato)
        except json.JSONDecodeError:
            continue
        lista = dados.get(chave) if isinstance(dados, dict) else dados
        if isinstance(lista, list):
            return [c for c in lista if isinstance(c, dict)]
    raise ErroGeracao("O gerador devolveu um formato inválido. Tente de novo.")


def filtrar(
    brutos: list[dict], textos_por_trecho: dict[int, str], quantidade: int
) -> ResultadoGeracao:
    aceitos: list[CartaoGerado] = []
    vistos: set[str] = set()
    for item in brutos:
        cartao = _validar(item, textos_por_trecho)
        chave = cartao.pergunta.lower() if cartao else ""
        if cartao and chave not in vistos and len(aceitos) < quantidade:
            aceitos.append(cartao)
            vistos.add(chave)
    return ResultadoGeracao(aceitos, descartados=len(brutos) - len(aceitos))


def _validar(item: dict, textos_por_trecho: dict[int, str]) -> CartaoGerado | None:
    trecho_id = como_id(item.get("trecho"))
    pergunta = " ".join(str(item.get("pergunta") or "").split())
    resposta = limpar_resposta(str(item.get("resposta") or ""))
    if trecho_id not in textos_por_trecho or not pergunta or not resposta:
        return None
    if len(pergunta) > MAXIMO_PERGUNTA or len(resposta) > MAXIMO_RESPOSTA:
        return None
    if not pergunta_valida(pergunta) or not resposta_valida(resposta):
        return None
    if not sem_barra_perdida(f"{pergunta} {resposta}"):
        return None
    if not resposta_fiel(resposta, textos_por_trecho[trecho_id]):
        return None
    return CartaoGerado(trecho_id, pergunta, resposta)


def como_id(valor) -> int | None:
    """Aceita 12, "12" ou "T12"."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and (achado := re.fullmatch(r"\s*T?(\d+)\s*", valor)):
        return int(achado.group(1))
    return None


def _candidatos_json(bruto: str) -> list[str]:
    candidatos = [bruto.strip()]
    if cerca := re.search(r"```(?:json)?\s*(.*?)```", bruto, re.DOTALL):
        candidatos.append(cerca.group(1).strip())
    for abre, fecha in (("{", "}"), ("[", "]")):
        inicio, fim = bruto.find(abre), bruto.rfind(fecha)
        if 0 <= inicio < fim:
            candidatos.append(bruto[inicio : fim + 1])
    return candidatos
