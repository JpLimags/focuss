"""Lê o PDF do aluno num processo separado, com tempo e memória limitados.

Um PDF minúsculo pode ser feito para ocupar o processador por minutos ou encher a memória.
Aqui ele só consegue derrubar o próprio processo, nunca a API.

    python -m focuss.rag.leitor_pdf < arquivo.pdf     escreve o resultado em JSON
"""

from __future__ import annotations

import json
import subprocess
import sys

from focuss.rag import extracao_pdf
from focuss.rag.extracao_pdf import ErroPdf, Pagina, PdfInvalido, TextoExtraido

TEMPO_MAXIMO = 60  # segundos
MEMORIA_MAXIMA = 1024 * 1024 * 1024
_ERROS = {c.__name__: c for c in (ErroPdf, *ErroPdf.__subclasses__())}


def extrair_isolado(conteudo: bytes, tempo_maximo: float = TEMPO_MAXIMO) -> TextoExtraido:
    """Como extrair_texto, mas num processo à parte. Levanta ErroPdf em qualquer falha."""
    extracao_pdf.validar_bytes(conteudo)
    try:
        r = subprocess.run(
            [sys.executable, "-m", "focuss.rag.leitor_pdf"],
            input=conteudo,
            capture_output=True,
            timeout=tempo_maximo,
            check=False,
        )
    except subprocess.TimeoutExpired as erro:
        raise PdfInvalido(
            "Este PDF demora demais para ler. Divida em partes menores e envie de novo."
        ) from erro
    if r.returncode != 0:
        raise PdfInvalido("Não foi possível ler o PDF. O arquivo pode estar corrompido.")
    dados = json.loads(r.stdout)
    if "erro" in dados:
        raise _ERROS[dados["erro"]](dados["mensagem"])
    return TextoExtraido(tuple(Pagina(n, t) for n, t in dados["paginas"]))


def _limitar_memoria() -> None:
    if sys.platform != "win32":  # no Windows (desenvolvimento) vale só o limite de tempo
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORIA_MAXIMA, MEMORIA_MAXIMA))


def _principal() -> None:
    _limitar_memoria()
    try:
        extraido = extracao_pdf.extrair_texto(sys.stdin.buffer.read())
        saida = {"paginas": [[p.numero, p.texto] for p in extraido.paginas]}
    except ErroPdf as erro:
        saida = {"erro": type(erro).__name__, "mensagem": str(erro)}
    sys.stdout.write(json.dumps(saida))  # só ASCII: não depende do idioma do sistema


if __name__ == "__main__":
    _principal()
