"""Funções de apoio: erros de API, validação e proteção de rotas."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import session


class Erro(Exception):
    """Erro de negócio devolvido ao front-end como JSON."""

    def __init__(self, mensagem, status=400, extra=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status
        self.extra = extra or {}


def login_obrigatorio(f):
    @wraps(f)
    def interno(*args, **kwargs):
        if not session.get("uid"):
            raise Erro("Sessão expirada. Entre novamente.", 401)
        return f(*args, **kwargs)

    return interno


def uid():
    return session["uid"]


def limpa(valor, maximo=200):
    if valor is None:
        return ""
    return str(valor).strip()[:maximo]


def data_hora(valor, campo="Data"):
    """Valida e normaliza 'AAAA-MM-DDTHH:MM'."""
    try:
        return datetime.fromisoformat(str(valor)).strftime("%Y-%m-%dT%H:%M")
    except (ValueError, TypeError):
        raise Erro(f"{campo} inválida.")


def so_data(valor, campo="Data", obrigatoria=False):
    if not valor:
        if obrigatoria:
            raise Erro(f"Informe a {campo.lower()}.")
        return ""
    try:
        return datetime.strptime(str(valor)[:10], "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise Erro(f"{campo} inválida.")


def centavos(valor):
    """Converte reais (12,50 ou 12.5) em centavos inteiros."""
    if valor in (None, ""):
        return 0
    try:
        d = Decimal(str(valor).replace(",", "."))
    except InvalidOperation:
        raise Erro("Valor inválido.")
    if d < 0 or d > Decimal("10000000"):
        raise Erro("Valor fora do intervalo permitido.")
    return int((d * 100).quantize(Decimal("1")))


def reais(c):
    return round((c or 0) / 100, 2)
