import smtplib
from email.message import EmailMessage
from typing import Optional
from .crypto import decrypt_password
from .settings import settings

def verify_smtp_and_send_test(
    auth_type: str,
    host: str,
    port: int,
    username: Optional[str],
    encrypted_password: Optional[str],
    test_to: str,
    from_address: Optional[str] = None,
    test_subject: str = "Test Email from HRMS",
    test_body: str = "This is a test email for verification."
) -> dict:
    password = decrypt_password(encrypted_password) if encrypted_password else None
    from_addr = from_address or settings.TEST_FROM_ADDRESS

    msg = EmailMessage()
    msg["Subject"] = test_subject
    msg["From"] = from_addr
    msg["To"] = test_to
    msg.set_content(test_body)

    try:
        if auth_type == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=10)
        else:
            server = smtplib.SMTP(host, port, timeout=10)

        server.ehlo()
        if auth_type in ("starttls", "tls"):
            server.starttls()
            server.ehlo()

        if username:
            server.login(username, password)

        server.send_message(msg)
        server.quit()
        return {"success": True, "message": "Verification email sent"}
    except Exception as e:
        return {"success": False, "message": f"SMTP verification failed: {str(e)}"}