"""Envio de e-mail plugável.

Ordem: BREVO_API_KEY (API HTTPS, funciona no Render free) → SMTP_HOST (STARTTLS, ex.: Gmail
com senha de app) → só log, para desenvolvimento e testes. `ENVIADOS` guarda as últimas
mensagens para os testes.
"""

from __future__ import annotations

import json
import logging
import smtplib
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr

from app.core.config import settings

log = logging.getLogger("roommatch.email")
ENVIADOS: list[dict] = []
BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def envio_ativo() -> bool:
    """True com Brevo ou SMTP configurado — aí o link chega de verdade na caixa de entrada."""
    return bool((settings.brevo_api_key or "").strip() or (settings.smtp_host or "").strip())


def _enviar_brevo(para: str, assunto: str, texto: str) -> None:
    nome, endereco = parseaddr(settings.smtp_from)
    corpo = {
        "sender": {"name": nome or "RoomMatch", "email": endereco},
        "to": [{"email": para}],
        "subject": assunto,
        "textContent": texto,
    }
    req = urllib.request.Request(
        BREVO_URL,
        data=json.dumps(corpo).encode(),
        headers={
            "api-key": settings.brevo_api_key.strip(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10):
        pass


def _enviar_smtp(para: str, assunto: str, texto: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = para
    msg["Subject"] = assunto
    msg.set_content(texto)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            # Senha de app do Google vem como "abcd efgh ijkl mnop"; os espaços não fazem parte.
            smtp.login(settings.smtp_user, settings.smtp_password.replace(" ", ""))
        smtp.send_message(msg)


def enviar(para: str, assunto: str, texto: str) -> None:
    ENVIADOS.append({"para": para, "assunto": assunto, "texto": texto})
    del ENVIADOS[:-50]
    if not envio_ativo():
        log.warning("E-mail (sem SMTP configurado) para %s: %s\n%s", para, assunto, texto)
        return
    try:
        if (settings.brevo_api_key or "").strip():
            _enviar_brevo(para, assunto, texto)
        else:
            _enviar_smtp(para, assunto, texto)
    except (OSError, smtplib.SMTPException):
        # Falha de e-mail não pode derrubar a requisição (nem revelar se a conta existe).
        log.exception("Falha ao enviar e-mail para %s", para)
