"""Login por e-mail e senha, cadastro e sessão."""
import re
import secrets
import sqlite3

from flask import Blueprint, current_app, redirect, render_template, request, session, jsonify
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from util import Erro, limpa

bp = Blueprint("auth", __name__)

# Hash falso usado para gastar o mesmo tempo quando o e-mail não existe.
_HASH_FALSO = generate_password_hash("senha-falsa-para-igualar-tempo")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MAX_TENTATIVAS = 5


def registro_permitido():
    if current_app.config["REGISTRO_ABERTO"]:
        return True
    total = get_db().execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    return total == 0  # a primeira conta (administrador) sempre pode ser criada


def _dados():
    return request.get_json(silent=True) or {}


def _abrir_sessao(usuario_id):
    session.clear()
    session.permanent = True
    session["uid"] = usuario_id
    session["csrf"] = secrets.token_urlsafe(32)


@bp.get("/login")
def pagina_login():
    if session.get("uid"):
        return redirect("/")
    return render_template("login.html", registro=registro_permitido())


@bp.get("/")
def pagina_app():
    if not session.get("uid"):
        return redirect("/login")
    usuario = get_db().execute("SELECT nome FROM usuarios WHERE id=?", (session["uid"],)).fetchone()
    if usuario is None:  # usuário removido
        session.clear()
        return redirect("/login")
    return render_template(
        "app.html", usuario=usuario["nome"], clinica=current_app.config["MODULO_CLINICA"]
    )


@bp.post("/api/auth/login")
def login():
    d = _dados()
    email = limpa(d.get("email"), 120).lower()
    senha = str(d.get("senha") or "")
    conn = get_db()

    falhas = conn.execute(
        "SELECT COUNT(*) FROM tentativas_login WHERE email=? AND quando > datetime('now','-10 minutes')",
        (email,),
    ).fetchone()[0]
    if falhas >= MAX_TENTATIVAS:
        raise Erro("Muitas tentativas. Aguarde 10 minutos e tente de novo.", 429)

    usuario = conn.execute("SELECT * FROM usuarios WHERE email=?", (email,)).fetchone()
    valido = check_password_hash(usuario["senha_hash"] if usuario else _HASH_FALSO, senha)
    if not (usuario and valido):
        conn.execute("INSERT INTO tentativas_login(email) VALUES (?)", (email,))
        conn.commit()
        raise Erro("E-mail ou senha incorretos.", 401)

    conn.execute("DELETE FROM tentativas_login WHERE email=?", (email,))
    conn.commit()
    _abrir_sessao(usuario["id"])
    return jsonify(ok=True)


@bp.post("/api/auth/registro")
def registro():
    if not registro_permitido():
        raise Erro("O cadastro de novas contas está desativado.", 403)
    d = _dados()
    nome = limpa(d.get("nome"), 100)
    email = limpa(d.get("email"), 120).lower()
    senha = str(d.get("senha") or "")
    if not nome:
        raise Erro("Informe seu nome.")
    if not _EMAIL.fullmatch(email):
        raise Erro("Informe um e-mail válido.")
    if len(senha) < 8:
        raise Erro("A senha precisa ter pelo menos 8 caracteres.")
    if len(senha) > 200:
        raise Erro("Senha muito longa.")

    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO usuarios(nome, email, senha_hash) VALUES (?,?,?)",
            (nome, email, generate_password_hash(senha)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise Erro("Este e-mail já está cadastrado.", 409)
    _abrir_sessao(cur.lastrowid)
    return jsonify(ok=True), 201


@bp.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(ok=True)
