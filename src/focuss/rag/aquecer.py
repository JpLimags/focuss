"""Carrega o LLM local na placa antes do uso: python -m focuss.rag.aquecer

A primeira geração depois de ligar o Ollama leva uns 3 minutos; as seguintes, segundos.
Termina com erro se a IA não responder.
"""

from __future__ import annotations

import sys
import time

from focuss.rag.geracao import ClienteLLM, ErroGeracao, cliente_do_ambiente
from focuss.rag.geracao_itens import SISTEMA

TENTATIVAS = 4


def aquecer(cliente: ClienteLLM, tentativas: int = TENTATIVAS, espera: float = 5) -> bool:
    """Duas respostas seguidas: a primeira paga a carga do modelo, a segunda confirma."""
    seguidas = 0
    for _ in range(tentativas):
        inicio = time.monotonic()
        try:
            cliente.completar(SISTEMA, 'Responda só {"itens": []}')
        except ErroGeracao as erro:
            seguidas = 0
            print(f"Ainda não: {erro} ({erro.__cause__!r})", flush=True)
            time.sleep(espera)
            continue
        seguidas += 1
        print(f"Resposta em {time.monotonic() - inicio:.0f} s", flush=True)
        if seguidas == 2:
            return True
    return False


if __name__ == "__main__":
    cliente = cliente_do_ambiente()
    if cliente is None:
        sys.exit("Defina FOCUSS_LLM_URL e FOCUSS_LLM_MODELO.")
    sys.exit(0 if aquecer(cliente) else "A IA não respondeu.")
