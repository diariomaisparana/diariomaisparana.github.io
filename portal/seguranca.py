"""Login do painel, proteção CSRF, limite de tentativas e cabeçalhos HTTP."""
import hmac
import secrets
import time
from collections import defaultdict
from functools import wraps

from flask import abort, current_app, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

# pbkdf2 funciona em qualquer Python, inclusive o do macOS, que não traz scrypt
METODO_HASH = "pbkdf2:sha256:600000"
MAX_TENTATIVAS = 5
JANELA_SEGUNDOS = 300
_falhas = defaultdict(list)


def sincronizar_admin():
    """O .env é a referência. O banco guarda somente o hash da senha."""
    usuario = current_app.config["ADMIN_USER"]
    senha = current_app.config["ADMIN_PASSWORD"]
    if not senha:
        current_app.logger.warning("ADMIN_PASSWORD vazio: o acesso ao painel segue com a senha já gravada, se houver.")
        return
    atual = db.um("SELECT * FROM admin WHERE id = 1")
    if atual and atual["usuario"] == usuario and check_password_hash(atual["senha_hash"], senha):
        return
    db.executar("INSERT OR REPLACE INTO admin (id, usuario, senha_hash) VALUES (1, ?, ?)",
                usuario, generate_password_hash(senha, method=METODO_HASH))


def bloqueado(ip):
    limite = time.time() - JANELA_SEGUNDOS
    _falhas[ip] = [t for t in _falhas[ip] if t > limite]
    return len(_falhas[ip]) >= MAX_TENTATIVAS


def autenticar(usuario, senha, ip):
    admin = db.um("SELECT * FROM admin WHERE id = 1")
    senha_ok = bool(admin) and check_password_hash(admin["senha_hash"], senha)
    usuario_ok = bool(admin) and hmac.compare_digest(admin["usuario"].encode(), usuario.encode())
    if not (senha_ok and usuario_ok):
        _falhas[ip].append(time.time())
        return False
    _falhas.pop(ip, None)
    session.clear()
    session.permanent = True
    session["admin"] = admin["senha_hash"][-16:]
    return True


def logado():
    marca = session.get("admin")
    if not marca:
        return False
    # Trocar a senha encerra as sessões antigas
    admin = db.um("SELECT senha_hash FROM admin WHERE id = 1")
    return bool(admin) and hmac.compare_digest(marca, admin["senha_hash"][-16:])


def exige_login(funcao):
    @wraps(funcao)
    def protegida(*args, **kwargs):
        if not logado():
            return redirect(url_for("admin.entrar"))
        return funcao(*args, **kwargs)
    return protegida


def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def registrar(app):
    app.jinja_env.globals["csrf"] = token_csrf

    @app.before_request
    def conferir_csrf():
        if request.method == "POST":
            enviado = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
            if not hmac.compare_digest(session.get("csrf", "").encode(), enviado.encode()) or not enviado:
                abort(400, "Sua sessão expirou. Volte, recarregue a página e envie de novo.")

    @app.after_request
    def cabecalhos(resposta):
        resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
        resposta.headers.setdefault("X-Frame-Options", "DENY")
        resposta.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resposta.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' https: http: data:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )
        if request.path.startswith("/admin"):
            resposta.headers["Cache-Control"] = "no-store"
        return resposta
