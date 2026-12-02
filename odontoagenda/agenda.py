"""Módulo Agenda: contatos, compromissos e resumo do dia."""
import re
from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, request

from db import get_db
from util import Erro, data_hora, limpa, login_obrigatorio, reais, so_data, uid

bp = Blueprint("agenda", __name__, url_prefix="/api")

STATUS = ("agendado", "confirmado", "concluido", "cancelado")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


# ---------- Contatos ----------
def dados_contato(d):
    nome = limpa(d.get("nome"), 120)
    if not nome:
        raise Erro("Informe o nome do contato.")
    email = limpa(d.get("email"), 120).lower()
    if email and not _EMAIL.fullmatch(email):
        raise Erro("E-mail do contato inválido.")
    return nome, limpa(d.get("telefone"), 30), email, limpa(d.get("observacoes"), 1000)


def contato_do_usuario(contato_id):
    c = get_db().execute(
        "SELECT * FROM contatos WHERE id=? AND usuario_id=?", (contato_id, uid())
    ).fetchone()
    if c is None:
        raise Erro("Contato não encontrado.", 404)
    return c


@bp.get("/contatos")
@login_obrigatorio
def listar_contatos():
    q = limpa(request.args.get("q"), 80)
    sql = (
        "SELECT c.id, c.nome, c.telefone, c.email, c.observacoes, p.id AS paciente_id "
        "FROM contatos c LEFT JOIN pacientes p ON p.contato_id = c.id WHERE c.usuario_id=?"
    )
    args = [uid()]
    if q:
        sql += " AND (c.nome LIKE ? OR c.telefone LIKE ? OR c.email LIKE ?)"
        args += [f"%{q}%"] * 3
    sql += " ORDER BY c.nome COLLATE NOCASE"
    return jsonify([dict(r) for r in get_db().execute(sql, args)])


@bp.post("/contatos")
@login_obrigatorio
def criar_contato():
    nome, tel, email, obs = dados_contato(request.get_json(silent=True) or {})
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO contatos(usuario_id, nome, telefone, email, observacoes) VALUES (?,?,?,?,?)",
        (uid(), nome, tel, email, obs),
    )
    conn.commit()
    return jsonify(id=cur.lastrowid), 201


@bp.put("/contatos/<int:contato_id>")
@login_obrigatorio
def editar_contato(contato_id):
    contato_do_usuario(contato_id)
    nome, tel, email, obs = dados_contato(request.get_json(silent=True) or {})
    conn = get_db()
    conn.execute(
        "UPDATE contatos SET nome=?, telefone=?, email=?, observacoes=? WHERE id=?",
        (nome, tel, email, obs, contato_id),
    )
    conn.commit()
    return jsonify(ok=True)


@bp.delete("/contatos/<int:contato_id>")
@login_obrigatorio
def excluir_contato(contato_id):
    contato_do_usuario(contato_id)
    conn = get_db()
    conn.execute("DELETE FROM contatos WHERE id=?", (contato_id,))
    conn.commit()
    return jsonify(ok=True)


# ---------- Compromissos ----------
def dados_compromisso(d):
    titulo = limpa(d.get("titulo"), 120)
    inicio = data_hora(d.get("inicio"), "Data de início")
    fim = data_hora(d.get("fim"), "Horário de término")
    if fim <= inicio:
        raise Erro("O término deve ser depois do início.")
    status = d.get("status") or "agendado"
    if status not in STATUS:
        raise Erro("Situação inválida.")
    contato_id = d.get("contato_id") or None
    if contato_id:
        contato_id = contato_do_usuario(int(contato_id))["id"]
    if not titulo and not contato_id:
        raise Erro("Informe um título ou escolha um contato.")
    return titulo, inicio, fim, status, contato_id, limpa(d.get("observacoes"), 1000)


def conflitos(inicio, fim, ignorar_id=0):
    sql = (
        "SELECT k.id, k.titulo, k.inicio, k.fim, c.nome AS contato_nome FROM compromissos k "
        "LEFT JOIN contatos c ON c.id = k.contato_id "
        "WHERE k.usuario_id=? AND k.status!='cancelado' AND k.id!=? AND k.inicio < ? AND k.fim > ?"
    )
    return [dict(r) for r in get_db().execute(sql, (uid(), ignorar_id, fim, inicio))]


@bp.get("/compromissos")
@login_obrigatorio
def listar_compromissos():
    de = so_data(request.args.get("de"), "Data inicial", True)
    ate = so_data(request.args.get("ate"), "Data final", True)
    limite = (datetime.strptime(ate, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%dT00:00")
    linhas = get_db().execute(
        "SELECT k.id, k.titulo, k.inicio, k.fim, k.status, k.observacoes, k.contato_id, "
        "c.nome AS contato_nome, c.telefone AS contato_telefone, p.id AS paciente_id "
        "FROM compromissos k LEFT JOIN contatos c ON c.id = k.contato_id "
        "LEFT JOIN pacientes p ON p.contato_id = c.id "
        "WHERE k.usuario_id=? AND k.inicio >= ? AND k.inicio < ? ORDER BY k.inicio",
        (uid(), de + "T00:00", limite),
    )
    return jsonify([dict(r) for r in linhas])


def _salvar_compromisso(compromisso_id=None):
    d = request.get_json(silent=True) or {}
    titulo, inicio, fim, status, contato_id, obs = dados_compromisso(d)
    if status != "cancelado" and not d.get("forcar"):
        achados = conflitos(inicio, fim, compromisso_id or 0)
        if achados:
            raise Erro("Já existe compromisso neste horário.", 409, {"conflitos": achados})
    conn = get_db()
    if compromisso_id is None:
        cur = conn.execute(
            "INSERT INTO compromissos(usuario_id, contato_id, titulo, inicio, fim, status, observacoes) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid(), contato_id, titulo, inicio, fim, status, obs),
        )
        compromisso_id = cur.lastrowid
    else:
        conn.execute(
            "UPDATE compromissos SET contato_id=?, titulo=?, inicio=?, fim=?, status=?, observacoes=? WHERE id=?",
            (contato_id, titulo, inicio, fim, status, obs, compromisso_id),
        )
    conn.commit()
    return compromisso_id


def compromisso_do_usuario(compromisso_id):
    k = get_db().execute(
        "SELECT id FROM compromissos WHERE id=? AND usuario_id=?", (compromisso_id, uid())
    ).fetchone()
    if k is None:
        raise Erro("Compromisso não encontrado.", 404)


@bp.post("/compromissos")
@login_obrigatorio
def criar_compromisso():
    return jsonify(id=_salvar_compromisso()), 201


@bp.put("/compromissos/<int:compromisso_id>")
@login_obrigatorio
def editar_compromisso(compromisso_id):
    compromisso_do_usuario(compromisso_id)
    _salvar_compromisso(compromisso_id)
    return jsonify(ok=True)


@bp.delete("/compromissos/<int:compromisso_id>")
@login_obrigatorio
def excluir_compromisso(compromisso_id):
    compromisso_do_usuario(compromisso_id)
    conn = get_db()
    conn.execute("DELETE FROM compromissos WHERE id=?", (compromisso_id,))
    conn.commit()
    return jsonify(ok=True)


# ---------- Resumo (tela inicial) ----------
@bp.get("/resumo")
@login_obrigatorio
def resumo():
    hoje = so_data(request.args.get("hoje"), "Data", True)
    amanha = (datetime.strptime(hoje, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    em7 = (datetime.strptime(hoje, "%Y-%m-%d") + timedelta(days=8)).strftime("%Y-%m-%d")
    conn = get_db()
    hoje_lista = conn.execute(
        "SELECT k.id, k.titulo, k.inicio, k.fim, k.status, c.nome AS contato_nome, c.telefone AS contato_telefone "
        "FROM compromissos k LEFT JOIN contatos c ON c.id=k.contato_id "
        "WHERE k.usuario_id=? AND k.inicio >= ? AND k.inicio < ? AND k.status!='cancelado' ORDER BY k.inicio",
        (uid(), hoje + "T00:00", amanha + "T00:00"),
    )
    proximos = conn.execute(
        "SELECT COUNT(*) FROM compromissos WHERE usuario_id=? AND status!='cancelado' AND inicio >= ? AND inicio < ?",
        (uid(), hoje + "T00:00", em7 + "T00:00"),
    ).fetchone()[0]
    total_contatos = conn.execute("SELECT COUNT(*) FROM contatos WHERE usuario_id=?", (uid(),)).fetchone()[0]
    saida = {
        "hoje": [dict(r) for r in hoje_lista],
        "proximos7dias": proximos,
        "contatos": total_contatos,
    }
    if current_app.config["MODULO_CLINICA"]:
        saida["pacientes"] = conn.execute(
            "SELECT COUNT(*) FROM pacientes WHERE usuario_id=?", (uid(),)
        ).fetchone()[0]
        saida["a_receber"] = reais(
            conn.execute(
                "SELECT COALESCE(SUM(valor_centavos),0) FROM atendimentos WHERE usuario_id=? AND pago=0",
                (uid(),),
            ).fetchone()[0]
        )
    return jsonify(saida)
