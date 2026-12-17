from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import smtplib
from email.message import EmailMessage


def password_hash(password: str) -> str:
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1)
    return "scrypt$"+salt.hex()+"$"+digest.hex()


def password_matches(password: str, encoded: str) -> bool:
    try:
        scheme,salt_hex,digest_hex=encoded.split("$",2)
        if scheme!="scrypt": return False
        digest=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt_hex),n=2**14,r=8,p=1)
        return hmac.compare_digest(digest.hex(),digest_hex)
    except (ValueError,TypeError):
        return False


def digest_token(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def email_configured() -> bool:
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))


def send_email(to: str, subject: str, body: str) -> bool:
    host=os.getenv("SMTP_HOST","").strip()
    sender=os.getenv("SMTP_FROM","").strip()
    if not host or not sender:
        return False
    port=int(os.getenv("SMTP_PORT","587"))
    timeout=float(os.getenv("SMTP_TIMEOUT","15"))
    message=EmailMessage()
    message["From"]=sender; message["To"]=to; message["Subject"]=subject
    message.set_content(body)
    if port==465:
        with smtplib.SMTP_SSL(host,port,timeout=timeout) as smtp:
            _login(smtp); smtp.send_message(message)
    else:
        with smtplib.SMTP(host,port,timeout=timeout) as smtp:
            smtp.ehlo()
            if os.getenv("SMTP_STARTTLS","true").lower() in ("1","true","yes","on"):
                smtp.starttls(); smtp.ehlo()
            _login(smtp); smtp.send_message(message)
    return True


def _login(smtp) -> None:
    username=os.getenv("SMTP_USERNAME","")
    password=os.getenv("SMTP_PASSWORD","")
    if username:
        smtp.login(username,password)

