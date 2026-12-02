"""Banco de dados SQLite.

As tabelas da clínica (pacientes, procedimentos, atendimentos) são sempre criadas,
mesmo com o módulo clínico desligado. Assim, ao ligar o módulo depois
(MODULO_CLINICA=1), tudo já está pronto e ligado aos contatos existentes.
"""
import sqlite3
from contextlib import closing

from flask import current_app, g

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tentativas_login (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    quando TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ===== Módulo Agenda =====
CREATE TABLE IF NOT EXISTS contatos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    telefone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    observacoes TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS compromissos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    contato_id INTEGER REFERENCES contatos(id) ON DELETE SET NULL,
    titulo TEXT NOT NULL,
    inicio TEXT NOT NULL,
    fim TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'agendado'
        CHECK (status IN ('agendado','confirmado','concluido','cancelado')),
    observacoes TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ===== Módulo Clínica Odontológica =====
CREATE TABLE IF NOT EXISTS pacientes (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    contato_id INTEGER NOT NULL UNIQUE REFERENCES contatos(id) ON DELETE CASCADE,
    data_nascimento TEXT NOT NULL DEFAULT '',
    convenio TEXT NOT NULL DEFAULT '',
    alergias TEXT NOT NULL DEFAULT '',
    historico TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS procedimentos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS atendimentos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    paciente_id INTEGER NOT NULL REFERENCES pacientes(id) ON DELETE CASCADE,
    procedimento_id INTEGER REFERENCES procedimentos(id) ON DELETE SET NULL,
    descricao TEXT NOT NULL,
    data TEXT NOT NULL,
    dente TEXT NOT NULL DEFAULT '',
    valor_centavos INTEGER NOT NULL DEFAULT 0,
    pago INTEGER NOT NULL DEFAULT 0,
    observacoes TEXT NOT NULL DEFAULT '',
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS ix_contatos_usuario ON contatos(usuario_id, nome);
CREATE INDEX IF NOT EXISTS ix_compromissos_periodo ON compromissos(usuario_id, inicio);
CREATE INDEX IF NOT EXISTS ix_atendimentos_paciente ON atendimentos(paciente_id, data);
CREATE INDEX IF NOT EXISTS ix_tentativas ON tentativas_login(email, quando);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def fechar_db(_erro=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def iniciar_db(app):
    with closing(sqlite3.connect(app.config["DATABASE"])) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(ESQUEMA)
        conn.commit()
    app.teardown_appcontext(fechar_db)
