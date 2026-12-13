"""Proteções que valem para todos os pedidos: tamanho máximo e cabeçalhos de segurança."""

from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from focuss.rag.extracao_pdf import TAMANHO_MAXIMO_BYTES

MAXIMO_PEDIDO = 64 * 1024  # JSON: o maior corpo legítimo é um cartão de 1.500 caracteres
MAXIMO_ENVIO = TAMANHO_MAXIMO_BYTES + 64 * 1024  # PDF + as bordas do formulário
ROTA_ENVIO = "/api/documentos"
_GRANDE = "O pedido é grande demais."

# Só carrega coisas do próprio site, e ninguém pode embuti-lo em outra página. O 'unsafe-inline'
# vale só para estilos (as barras de progresso usam style="width:..."), nunca para scripts.
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)


class Protecao:
    def __init__(self, app, https: bool) -> None:
        self.app = app
        self.cabecalhos = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",  # o link de senha nova não vaza para outros sites
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        }
        if https:
            self.cabecalhos["Strict-Transport-Security"] = "max-age=31536000"

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        caminho = scope["path"]
        maximo = MAXIMO_ENVIO if caminho == ROTA_ENVIO else MAXIMO_PEDIDO
        lidos = 0

        async def receber():
            nonlocal lidos
            mensagem = await receive()
            lidos += len(mensagem.get("body", b""))
            if lidos > maximo:  # sem Content-Length ou com um mentiroso
                raise HTTPException(413, _GRANDE)
            return mensagem

        async def enviar(mensagem):
            if mensagem["type"] == "http.response.start":
                cabecalhos = MutableHeaders(scope=mensagem)
                cabecalhos.update(self.cabecalhos)
                if caminho != "/docs":  # só existe em desenvolvimento e usa scripts de fora
                    cabecalhos["Content-Security-Policy"] = CSP
                if caminho.startswith("/api/"):
                    cabecalhos["Cache-Control"] = "no-store"
            await send(mensagem)

        declarado = dict(scope["headers"]).get(b"content-length", b"0")
        if not declarado.isdigit() or int(declarado) > maximo:
            await JSONResponse({"detail": _GRANDE}, 413)(scope, receive, enviar)
            return
        await self.app(scope, receber, enviar)
