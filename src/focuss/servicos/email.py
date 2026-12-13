"""Envio de e-mail (recuperação de senha).

Com FOCUSS_SMTP_HOST definido, envia por SMTP (ex.: Gmail com senha de app). Sem ele,
escreve a mensagem no terminal do servidor: dá para testar o fluxo sem configurar nada.
"""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Protocol

log = logging.getLogger("focuss.email")


class Carteiro(Protocol):
    def enviar(self, para: str, assunto: str, texto: str) -> None: ...


class CarteiroTerminal:
    """Para desenvolvimento: mostra o e-mail no terminal em vez de enviar."""

    def enviar(self, para: str, assunto: str, texto: str) -> None:
        print(f"\n--- E-mail para {para} ---\nAssunto: {assunto}\n\n{texto}\n---\n", flush=True)


class CarteiroSmtp:
    def __init__(
        self, host: str, porta: int, usuario: str, senha: str, remetente: str
    ) -> None:
        self.host, self.porta = host, porta
        self.usuario, self.senha, self.remetente = usuario, senha, remetente

    def enviar(self, para: str, assunto: str, texto: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.remetente, para, assunto
        msg.set_content(texto)
        try:
            if self.porta == 465:
                with smtplib.SMTP_SSL(self.host, self.porta, timeout=20) as smtp:
                    self._autenticar_e_enviar(smtp, msg)
            else:
                with smtplib.SMTP(self.host, self.porta, timeout=20) as smtp:
                    smtp.starttls()
                    self._autenticar_e_enviar(smtp, msg)
        except (smtplib.SMTPException, OSError):
            # Roda em segundo plano, depois da resposta: só registra a falha.
            log.exception("Falha ao enviar e-mail para %s", para)

    def _autenticar_e_enviar(self, smtp: smtplib.SMTP, msg: EmailMessage) -> None:
        if self.usuario:
            smtp.login(self.usuario, self.senha)
        smtp.send_message(msg)


def carteiro_do_ambiente() -> Carteiro:
    host = os.environ.get("FOCUSS_SMTP_HOST")
    if not host:
        return CarteiroTerminal()
    usuario = os.environ.get("FOCUSS_SMTP_USUARIO", "")
    return CarteiroSmtp(
        host=host,
        porta=int(os.environ.get("FOCUSS_SMTP_PORTA") or 587),
        usuario=usuario,
        senha=os.environ.get("FOCUSS_SMTP_SENHA", ""),
        remetente=os.environ.get("FOCUSS_SMTP_REMETENTE") or usuario,
    )


def texto_redefinicao(nome: str, link: str) -> str:
    return (
        f"Oi, {nome}!\n\n"
        "Recebemos um pedido para trocar a senha da sua conta no Focuss.\n"
        f"Para escolher uma senha nova, abra este link (vale por 30 minutos):\n\n{link}\n\n"
        "Se não foi você, pode ignorar este e-mail: sua senha continua a mesma.\n"
    )
