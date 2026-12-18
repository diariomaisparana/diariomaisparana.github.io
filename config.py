"""Configuração técnica, lida do ambiente (.env).

A identidade do portal (nome, cores, menu, feeds) fica em portal/whitelabel.py
e, depois da primeira execução, no banco, editável pelo painel.
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

CHAVE_EXEMPLO = "troque-esta-chave"
SENHA_EXEMPLO = "troque-esta-senha"


def _caminho(variavel, padrao):
    valor = os.getenv(variavel, "").strip()
    return Path(valor).expanduser() if valor else padrao


def _inteiro(variavel, padrao):
    try:
        return int(os.getenv(variavel, "") or padrao)
    except ValueError:
        return padrao


def carregar():
    producao = os.getenv("APP_ENV", "development").strip().lower() == "production"
    chave = os.getenv("SECRET_KEY", "").strip()
    senha = os.getenv("ADMIN_PASSWORD", "").strip()

    if producao and (not chave or chave == CHAVE_EXEMPLO):
        raise RuntimeError("Defina uma SECRET_KEY própria no ambiente de produção.")
    if producao and (not senha or senha == SENHA_EXEMPLO):
        raise RuntimeError("Defina uma ADMIN_PASSWORD própria no ambiente de produção.")

    return {
        "PRODUCAO": producao,
        "ESTATICO": 0,  # páginas por editoria na versão estática (publicar.py)
        "SECRET_KEY": chave or secrets.token_hex(32),
        "ADMIN_USER": os.getenv("ADMIN_USER", "admin").strip() or "admin",
        "ADMIN_PASSWORD": senha,
        "DATABASE_PATH": _caminho("DATABASE_PATH", BASE_DIR / "instance" / "portal.db"),
        "UPLOAD_DIR": _caminho("UPLOAD_DIR", BASE_DIR / "instance" / "uploads"),
        "CACHE_TTL_MINUTES": _inteiro("CACHE_TTL_MINUTES", 30),
        "MAX_CONTENT_LENGTH": 8 * 1024 * 1024,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": producao,
        "PERMANENT_SESSION_LIFETIME": 60 * 60 * 12,
    }
