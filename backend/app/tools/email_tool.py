"""IMAP email reading tool — lets an agent actually USE an email credential.

Used by the Blindfold agent demo to prove a sealed credential is not just protected
but usable: the agent fetches real emails, with vs without Blindfold.
"""
from __future__ import annotations

import asyncio
import email
import imaplib
import smtplib
from email.header import decode_header
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid, parseaddr

import structlog

log = structlog.get_logger("aurora.tools.email")

_IMAP_HOSTS = {
    "gmail.com": "imap.gmail.com",
    "googlemail.com": "imap.gmail.com",
    "outlook.com": "outlook.office365.com",
    "hotmail.com": "outlook.office365.com",
    "yahoo.com": "imap.mail.yahoo.com",
    "icloud.com": "imap.mail.me.com",
}
_SMTP_HOSTS = {
    "gmail.com": "smtp.gmail.com",
    "googlemail.com": "smtp.gmail.com",
    "outlook.com": "smtp.office365.com",
    "hotmail.com": "smtp.office365.com",
    "yahoo.com": "smtp.mail.yahoo.com",
    "icloud.com": "smtp.mail.me.com",
}


def imap_host_for(address: str) -> str:
    domain = address.split("@")[-1].lower()
    return _IMAP_HOSTS.get(domain, f"imap.{domain}")


def smtp_host_for(address: str) -> str:
    domain = address.split("@")[-1].lower()
    return _SMTP_HOSTS.get(domain, f"smtp.{domain}")


def _decode(value: str | None) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    out = []
    for text, enc in parts:
        if isinstance(text, bytes):
            try:
                out.append(text.decode(enc or "utf-8", errors="replace"))
            except Exception:  # noqa: BLE001
                out.append(text.decode("utf-8", errors="replace"))
        else:
            out.append(text)
    return "".join(out).strip()


def _body_text(msg: email.message.Message, limit: int = 1500) -> str:
    """Extract a plain-text snippet from an email message."""
    try:
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload.decode(errors="replace").strip()[:limit]
            return ""
        payload = msg.get_payload(decode=True)
        if payload:
            return payload.decode(errors="replace").strip()[:limit]
    except Exception:  # noqa: BLE001
        return ""
    return ""


def _fetch_sync(address: str, password: str, n: int, with_body: bool = False) -> list[dict]:
    host = imap_host_for(address)
    M = imaplib.IMAP4_SSL(host, 993)
    try:
        M.login(address, password)
        M.select("INBOX", readonly=True)
        typ, data = M.search(None, "ALL")
        ids = data[0].split()
        latest = ids[-n:][::-1] if ids else []
        out: list[dict] = []
        for idx, i in enumerate(latest):
            spec = "(RFC822)" if with_body else \
                "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE MESSAGE-ID)])"
            typ, msg_data = M.fetch(i, spec)
            if not msg_data or not msg_data[0]:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            item = {
                "index": idx + 1,
                "from": _decode(msg.get("From")),
                "subject": _decode(msg.get("Subject")) or "(no subject)",
                "date": (msg.get("Date") or "").strip(),
                "message_id": (msg.get("Message-ID") or "").strip(),
            }
            if with_body:
                item["body"] = _body_text(msg)
            out.append(item)
        return out
    finally:
        try:
            M.logout()
        except Exception:  # noqa: BLE001
            pass


def _send_sync(address: str, password: str, to: str, subject: str, body: str,
               in_reply_to: str | None = None) -> dict:
    host = smtp_host_for(address)
    msg = MIMEText(body, "plain", "utf-8")
    msg["From"] = formataddr(("", address))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid()
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    with smtplib.SMTP_SSL(host, 465, timeout=30) as s:
        s.login(address, password)
        s.sendmail(address, [parseaddr(to)[1] or to], msg.as_string())
    return {"to": to, "subject": subject, "message_id": msg["Message-ID"]}


async def fetch_latest_emails(address: str, password: str, n: int = 5,
                              with_body: bool = False) -> dict:
    """Fetch the latest N emails. Returns {ok, emails|error}."""
    try:
        emails = await asyncio.to_thread(_fetch_sync, address, password, n, with_body)
        return {"ok": True, "emails": emails, "host": imap_host_for(address)}
    except imaplib.IMAP4.error as exc:
        return {"ok": False, "error": f"IMAP auth/login failed: {exc}",
                "host": imap_host_for(address)}
    except Exception as exc:  # noqa: BLE001
        log.warning("email_fetch_failed", error=str(exc))
        return {"ok": False, "error": str(exc), "host": imap_host_for(address)}


async def send_email(address: str, password: str, to: str, subject: str, body: str,
                     in_reply_to: str | None = None) -> dict:
    """Send a real email via SMTP. Returns {ok, sent|error}."""
    try:
        sent = await asyncio.to_thread(
            _send_sync, address, password, to, subject, body, in_reply_to
        )
        return {"ok": True, "sent": sent}
    except smtplib.SMTPAuthenticationError as exc:
        return {"ok": False, "error": f"SMTP auth failed: {exc}"}
    except Exception as exc:  # noqa: BLE001
        log.warning("email_send_failed", error=str(exc))
        return {"ok": False, "error": str(exc)}
