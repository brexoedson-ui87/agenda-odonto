"""OdontoAgenda — agenda de contatos + gestão de clínica odontológica.

Execução:  python app.py     (abre em http://127.0.0.1:5000)

Variáveis de ambiente opcionais:
  MODULO_CLINICA=0     desliga o módulo clínico (fica só a agenda de contatos)
  REGISTRO_ABERTO=1    permite que qualquer pessoa crie conta (padrão: só a 1ª conta)
  SECRET_KEY=...       chave da sessão (por padrão é gerada em instance/secret.key)
  HTTPS=1              marca o cookie de sessão como "Secure" (use atrás de HTTPS)
  PORT=5000, HOST=127.0.0.1
"""
import hmac
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session

import agenda
import auth
import clinica
import db
from util import Erro


def _chave_secreta(pasta):
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    arquivo = pasta / "secret.key"
    if not arquivo.exists():
        arquivo.write_text(secrets.token_hex(32))
        try:
            arquivo.chmod(0o600)
        except OSError:
            pass
    return arquivo.read_text().strip()


def create_app(config=None):
    app = Flask(__name__)
    pasta = Path(app.root_path) / "instance"
    pasta.mkdir(exist_ok=True)

    app.config.update(
        SECRET_KEY=_chave_secreta(pasta),
        DATABASE=os.environ.get("DATABASE_PATH", str(pasta / "odontoagenda.db")),
        MODULO_CLINICA=os.environ.get("MODULO_CLINICA", "1") == "1",
        REGISTRO_ABERTO=os.environ.get("REGISTRO_ABERTO", "0") == "1",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("HTTPS", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=10),
        MAX_CONTENT_LENGTH=256 * 1024,
    )
    if config:
        app.config.update(config)

    db.iniciar_db(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(agenda.bp)
    if app.config["MODULO_CLINICA"]:
        app.register_blueprint(clinica.bp)

    @app.context_processor
    def contexto():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return {"csrf_token": session["csrf"]}

    @app.before_request
    def proteger_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            esperado = session.get("csrf", "")
            enviado = request.headers.get("X-CSRF-Token", "")
            if not esperado or not hmac.compare_digest(esperado, enviado):
                raise Erro("Requisição inválida. Recarregue a página.", 403)

    @app.after_request
    def cabecalhos(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "frame-ancestors 'none'; form-action 'self'"
        )
        if request.path.startswith("/api/") or request.path in ("/", "/login"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(Erro)
    def erro_negocio(e):
        return jsonify(erro=e.mensagem, **e.extra), e.status

    @app.errorhandler(404)
    def nao_encontrado(_e):
        if request.path.startswith("/api/"):
            return jsonify(erro="Recurso não encontrado."), 404
        return render_template("login.html", registro=False), 404

    @app.errorhandler(413)
    def grande_demais(_e):
        return jsonify(erro="Dados grandes demais."), 413

    @app.errorhandler(500)
    def erro_interno(_e):
        return jsonify(erro="Erro interno. Tente novamente."), 500

    return app


if __name__ == "__main__":
    create_app().run(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
