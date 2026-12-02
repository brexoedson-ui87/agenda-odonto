"""Módulo Clínica Odontológica: pacientes (ligados aos contatos), procedimentos e atendimentos.

Este módulo só é registrado quando MODULO_CLINICA=1 (padrão). Ele usa a mesma
tabela de contatos da agenda: todo paciente é um contato com ficha clínica.
"""
from datetime import date

from flask import Blueprint, jsonify, request

from agenda import contato_do_usuario, dados_contato
from db import get_db
from util import Erro, centavos, limpa, login_obrigatorio, reais, so_data, uid

bp = Blueprint("clinica", __name__, url_prefix="/api")


# ---------- Pacientes ----------
def paciente_do_usuario(paciente_id):
    p = get_db().execute(
        "SELECT * FROM pacientes WHERE id=? AND usuario_id=?", (paciente_id, uid())
    ).fetchone()
    if p is None:
        raise Erro("Paciente não encontrado.", 404)
    return p


def _ficha(d):
    return (
        so_data(d.get("data_nascimento"), "Data de nascimento"),
        limpa(d.get("convenio"), 100),
        limpa(d.get("alergias"), 500),
        limpa(d.get("historico"), 3000),
    )


_SQL_PACIENTES = (
    "SELECT p.id, p.contato_id, c.nome, c.telefone, c.email, c.observacoes, p.data_nascimento, "
    "p.convenio, p.alergias, p.historico, "
    "COALESCE((SELECT SUM(valor_centavos) FROM atendimentos a WHERE a.paciente_id=p.id AND a.pago=0),0) AS devido, "
    "(SELECT MAX(data) FROM atendimentos a WHERE a.paciente_id=p.id) AS ultimo_atendimento "
    "FROM pacientes p JOIN contatos c ON c.id = p.contato_id WHERE p.usuario_id=?"
)


def _paciente_json(r):
    d = dict(r)
    d["devido"] = reais(d["devido"])
    return d


@bp.get("/pacientes")
@login_obrigatorio
def listar_pacientes():
    q = limpa(request.args.get("q"), 80)
    sql, args = _SQL_PACIENTES, [uid()]
    if q:
        sql += " AND (c.nome LIKE ? OR c.telefone LIKE ? OR c.email LIKE ?)"
        args += [f"%{q}%"] * 3
    sql += " ORDER BY c.nome COLLATE NOCASE"
    return jsonify([_paciente_json(r) for r in get_db().execute(sql, args)])


@bp.get("/pacientes/<int:paciente_id>")
@login_obrigatorio
def ver_paciente(paciente_id):
    paciente_do_usuario(paciente_id)
    r = get_db().execute(_SQL_PACIENTES + " AND p.id=?", (uid(), paciente_id)).fetchone()
    return jsonify(_paciente_json(r))


@bp.post("/pacientes")
@login_obrigatorio
def criar_paciente():
    """Aceita contato_id (promove um contato existente) ou nome/telefone/email (cria os dois)."""
    d = request.get_json(silent=True) or {}
    nasc, convenio, alergias, historico = _ficha(d)
    conn = get_db()
    if d.get("contato_id"):
        contato = contato_do_usuario(int(d["contato_id"]))
        if conn.execute("SELECT 1 FROM pacientes WHERE contato_id=?", (contato["id"],)).fetchone():
            raise Erro("Este contato já é um paciente.", 409)
        contato_id = contato["id"]
    else:
        nome, tel, email, obs = dados_contato(d)
        contato_id = conn.execute(
            "INSERT INTO contatos(usuario_id, nome, telefone, email, observacoes) VALUES (?,?,?,?,?)",
            (uid(), nome, tel, email, obs),
        ).lastrowid
    cur = conn.execute(
        "INSERT INTO pacientes(usuario_id, contato_id, data_nascimento, convenio, alergias, historico) "
        "VALUES (?,?,?,?,?,?)",
        (uid(), contato_id, nasc, convenio, alergias, historico),
    )
    conn.commit()
    return jsonify(id=cur.lastrowid), 201


@bp.put("/pacientes/<int:paciente_id>")
@login_obrigatorio
def editar_paciente(paciente_id):
    p = paciente_do_usuario(paciente_id)
    d = request.get_json(silent=True) or {}
    nome, tel, email, obs = dados_contato(d)
    nasc, convenio, alergias, historico = _ficha(d)
    conn = get_db()
    conn.execute(
        "UPDATE contatos SET nome=?, telefone=?, email=?, observacoes=? WHERE id=?",
        (nome, tel, email, obs, p["contato_id"]),
    )
    conn.execute(
        "UPDATE pacientes SET data_nascimento=?, convenio=?, alergias=?, historico=? WHERE id=?",
        (nasc, convenio, alergias, historico, paciente_id),
    )
    conn.commit()
    return jsonify(ok=True)


@bp.delete("/pacientes/<int:paciente_id>")
@login_obrigatorio
def excluir_paciente(paciente_id):
    """Remove a ficha clínica e os atendimentos; o contato continua na agenda."""
    paciente_do_usuario(paciente_id)
    conn = get_db()
    conn.execute("DELETE FROM pacientes WHERE id=?", (paciente_id,))
    conn.commit()
    return jsonify(ok=True)


# ---------- Procedimentos (catálogo de preços) ----------
def _procedimento(d):
    nome = limpa(d.get("nome"), 120)
    if not nome:
        raise Erro("Informe o nome do procedimento.")
    return nome, centavos(d.get("valor"))


def procedimento_do_usuario(procedimento_id):
    p = get_db().execute(
        "SELECT * FROM procedimentos WHERE id=? AND usuario_id=?", (procedimento_id, uid())
    ).fetchone()
    if p is None:
        raise Erro("Procedimento não encontrado.", 404)
    return p


@bp.get("/procedimentos")
@login_obrigatorio
def listar_procedimentos():
    linhas = get_db().execute(
        "SELECT id, nome, valor_centavos FROM procedimentos WHERE usuario_id=? ORDER BY nome COLLATE NOCASE",
        (uid(),),
    )
    return jsonify([{"id": r["id"], "nome": r["nome"], "valor": reais(r["valor_centavos"])} for r in linhas])


@bp.post("/procedimentos")
@login_obrigatorio
def criar_procedimento():
    nome, valor = _procedimento(request.get_json(silent=True) or {})
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO procedimentos(usuario_id, nome, valor_centavos) VALUES (?,?,?)", (uid(), nome, valor)
    )
    conn.commit()
    return jsonify(id=cur.lastrowid), 201


@bp.put("/procedimentos/<int:procedimento_id>")
@login_obrigatorio
def editar_procedimento(procedimento_id):
    procedimento_do_usuario(procedimento_id)
    nome, valor = _procedimento(request.get_json(silent=True) or {})
    conn = get_db()
    conn.execute("UPDATE procedimentos SET nome=?, valor_centavos=? WHERE id=?", (nome, valor, procedimento_id))
    conn.commit()
    return jsonify(ok=True)


@bp.delete("/procedimentos/<int:procedimento_id>")
@login_obrigatorio
def excluir_procedimento(procedimento_id):
    procedimento_do_usuario(procedimento_id)
    conn = get_db()
    conn.execute("DELETE FROM procedimentos WHERE id=?", (procedimento_id,))
    conn.commit()
    return jsonify(ok=True)


# ---------- Atendimentos (histórico clínico e financeiro) ----------
def _atendimento(d):
    procedimento_id = d.get("procedimento_id") or None
    nome_proc = ""
    if procedimento_id:
        p = procedimento_do_usuario(int(procedimento_id))
        procedimento_id, nome_proc = p["id"], p["nome"]
    descricao = limpa(d.get("descricao"), 200) or nome_proc
    if not descricao:
        raise Erro("Informe a descrição ou escolha um procedimento.")
    data = so_data(d.get("data") or date.today().isoformat(), "Data do atendimento", True)
    return (
        procedimento_id,
        descricao,
        data,
        limpa(d.get("dente"), 20),
        centavos(d.get("valor")),
        1 if d.get("pago") else 0,
        limpa(d.get("observacoes"), 1000),
    )


def _atendimento_json(r):
    return {
        "id": r["id"],
        "paciente_id": r["paciente_id"],
        "procedimento_id": r["procedimento_id"],
        "descricao": r["descricao"],
        "data": r["data"],
        "dente": r["dente"],
        "valor": reais(r["valor_centavos"]),
        "pago": bool(r["pago"]),
        "observacoes": r["observacoes"],
    }


def atendimento_do_usuario(atendimento_id):
    a = get_db().execute(
        "SELECT * FROM atendimentos WHERE id=? AND usuario_id=?", (atendimento_id, uid())
    ).fetchone()
    if a is None:
        raise Erro("Atendimento não encontrado.", 404)
    return a


@bp.get("/pacientes/<int:paciente_id>/atendimentos")
@login_obrigatorio
def listar_atendimentos(paciente_id):
    paciente_do_usuario(paciente_id)
    linhas = get_db().execute(
        "SELECT * FROM atendimentos WHERE paciente_id=? ORDER BY data DESC, id DESC", (paciente_id,)
    )
    return jsonify([_atendimento_json(r) for r in linhas])


@bp.post("/pacientes/<int:paciente_id>/atendimentos")
@login_obrigatorio
def criar_atendimento(paciente_id):
    paciente_do_usuario(paciente_id)
    proc, desc, data, dente, valor, pago, obs = _atendimento(request.get_json(silent=True) or {})
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO atendimentos(usuario_id, paciente_id, procedimento_id, descricao, data, dente, "
        "valor_centavos, pago, observacoes) VALUES (?,?,?,?,?,?,?,?,?)",
        (uid(), paciente_id, proc, desc, data, dente, valor, pago, obs),
    )
    conn.commit()
    return jsonify(id=cur.lastrowid), 201


@bp.put("/atendimentos/<int:atendimento_id>")
@login_obrigatorio
def editar_atendimento(atendimento_id):
    atendimento_do_usuario(atendimento_id)
    proc, desc, data, dente, valor, pago, obs = _atendimento(request.get_json(silent=True) or {})
    conn = get_db()
    conn.execute(
        "UPDATE atendimentos SET procedimento_id=?, descricao=?, data=?, dente=?, valor_centavos=?, "
        "pago=?, observacoes=? WHERE id=?",
        (proc, desc, data, dente, valor, pago, obs, atendimento_id),
    )
    conn.commit()
    return jsonify(ok=True)


@bp.post("/atendimentos/<int:atendimento_id>/pago")
@login_obrigatorio
def alternar_pagamento(atendimento_id):
    a = atendimento_do_usuario(atendimento_id)
    conn = get_db()
    conn.execute("UPDATE atendimentos SET pago=? WHERE id=?", (0 if a["pago"] else 1, atendimento_id))
    conn.commit()
    return jsonify(pago=not a["pago"])


@bp.delete("/atendimentos/<int:atendimento_id>")
@login_obrigatorio
def excluir_atendimento(atendimento_id):
    atendimento_do_usuario(atendimento_id)
    conn = get_db()
    conn.execute("DELETE FROM atendimentos WHERE id=?", (atendimento_id,))
    conn.commit()
    return jsonify(ok=True)
