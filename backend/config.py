import os
import secrets
from pathlib import Path


def local_secret(name):
    if os.getenv(name):
        return os.environ[name]
    folder = Path(__file__).resolve().parents[1] / "instance"
    folder.mkdir(exist_ok=True)
    path = folder / name
    if not path.exists():
        try:
            with path.open("x") as stream:
                stream.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    return path.read_text().strip()


class LocalDevelopmentConfig:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///parking.sqlite3")
    SECURITY_PASSWORD_HASH = "bcrypt"
    SECURITY_PASSWORD_SALT = local_secret("SECURITY_PASSWORD_SALT")
    SECRET_KEY = local_secret("SECRET_KEY")
    SECURITY_TOKEN_AUTHENTICATION_HEADER = "Authentication-Token"
    SECURITY_JOIN_USER_ROLES = True
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = MAIL_USERNAME or "parking@example.invalid"
    MAIL_SUPPRESS_SEND = not (MAIL_USERNAME and MAIL_PASSWORD)
