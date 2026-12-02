"""Testes do fluxo completo. Execute:  python -m unittest -v"""
import os
import tempfile
import unittest

from app import create_app


class Base(unittest.TestCase):
    clinica = True

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.app = create_app({"DATABASE": self.tmp.name, "TESTING": True, "MODULO_CLINICA": self.clinica})
        self.c = self.app.test_client()

    def tearDown(self):
        for ext in ("", "-wal", "-shm"):
            try:
                os.unlink(self.tmp.name + ext)
            except OSError:
                pass

    # utilitários
    def token(self, client=None):
        client = client or self.c
        client.get("/login")
        with client.session_transaction() as s:
            return s["csrf"]

    def req(self, metodo, url, corpo=None, client=None, token=None):
        client = client or self.c
        token = token or self.token(client)
        return getattr(client, metodo)(url, json=corpo, headers={"X-CSRF-Token": token})

    def entrar(self, email="dra@clinica.com", senha="senha-forte-1", nome="Dra. Ana"):
        r = self.req("post", "/api/auth/registro", {"nome": nome, "email": email, "senha": senha})
        self.assertEqual(r.status_code, 201, r.json)
        return self.token()


class TestAuth(Base):
    def test_app_exige_login(self):
        self.assertEqual(self.c.get("/").status_code, 302)
        self.assertEqual(self.c.get("/api/contatos").status_code, 401)

    def test_csrf_obrigatorio(self):
        r = self.c.post("/api/auth/login", json={"email": "a@a.com", "senha": "x"})
        self.assertEqual(r.status_code, 403)

    def test_registro_e_login(self):
        self.entrar()
        self.assertEqual(self.c.get("/").status_code, 200)
        self.req("post", "/api/auth/logout")
        self.assertEqual(self.c.get("/").status_code, 302)
        r = self.req("post", "/api/auth/login", {"email": "DRA@clinica.com", "senha": "senha-forte-1"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/").status_code, 200)

    def test_senha_errada_e_bloqueio(self):
        self.entrar()
        self.req("post", "/api/auth/logout")
        for _ in range(5):
            r = self.req("post", "/api/auth/login", {"email": "dra@clinica.com", "senha": "errada"})
            self.assertEqual(r.status_code, 401)
        r = self.req("post", "/api/auth/login", {"email": "dra@clinica.com", "senha": "senha-forte-1"})
        self.assertEqual(r.status_code, 429)

    def test_validacoes_registro(self):
        for corpo in (
            {"nome": "", "email": "a@a.com", "senha": "12345678"},
            {"nome": "A", "email": "invalido", "senha": "12345678"},
            {"nome": "A", "email": "a@a.com", "senha": "curta"},
        ):
            self.assertEqual(self.req("post", "/api/auth/registro", corpo).status_code, 400)

    def test_so_primeira_conta_sem_registro_aberto(self):
        self.entrar()
        outro = self.app.test_client()
        r = self.req("post", "/api/auth/registro", {"nome": "B", "email": "b@b.com", "senha": "12345678"}, client=outro)
        self.assertEqual(r.status_code, 403)


class TestAgenda(Base):
    def setUp(self):
        super().setUp()
        self.entrar()

    def test_contatos_crud_e_busca(self):
        r = self.req("post", "/api/contatos", {"nome": "Maria Souza", "telefone": "(11) 91234-5678", "email": "maria@x.com"})
        self.assertEqual(r.status_code, 201)
        cid = r.json["id"]
        self.assertEqual(len(self.c.get("/api/contatos?q=maria").json), 1)
        self.assertEqual(len(self.c.get("/api/contatos?q=zzz").json), 0)
        self.assertEqual(self.req("put", f"/api/contatos/{cid}", {"nome": "Maria S.", "email": "invalido"}).status_code, 400)
        self.assertEqual(self.req("put", f"/api/contatos/{cid}", {"nome": "Maria S."}).status_code, 200)
        self.assertEqual(self.req("delete", f"/api/contatos/{cid}").status_code, 200)
        self.assertEqual(self.c.get("/api/contatos").json, [])

    def test_compromissos_e_conflito(self):
        cid = self.req("post", "/api/contatos", {"nome": "João"}).json["id"]
        base = {"contato_id": cid, "titulo": "Limpeza", "inicio": "2026-12-03T09:00", "fim": "2026-12-03T09:30"}
        r = self.req("post", "/api/compromissos", base)
        self.assertEqual(r.status_code, 201)
        kid = r.json["id"]
        # sobreposto -> 409 com a lista de conflitos
        r = self.req("post", "/api/compromissos", {**base, "inicio": "2026-12-03T09:15", "fim": "2026-12-03T10:00"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(len(r.json["conflitos"]), 1)
        # forçando, grava
        r = self.req("post", "/api/compromissos", {**base, "inicio": "2026-12-03T09:15", "fim": "2026-12-03T10:00", "forcar": True})
        self.assertEqual(r.status_code, 201)
        # horário colado (09:30-10:00 não conflita com 09:00-09:30)
        r = self.req("post", "/api/compromissos", {**base, "inicio": "2026-12-03T10:00", "fim": "2026-12-03T10:30"})
        self.assertEqual(r.status_code, 201)
        livre_id = r.json["id"]
        # término antes do início
        r = self.req("post", "/api/compromissos", {**base, "inicio": "2026-12-03T12:00", "fim": "2026-12-03T11:00"})
        self.assertEqual(r.status_code, 400)
        lista = self.c.get("/api/compromissos?de=2026-12-03&ate=2026-12-03").json
        self.assertEqual(len(lista), 3)
        self.assertEqual(self.c.get("/api/compromissos?de=2026-12-04&ate=2026-12-10").json, [])
        # editar sem conflitar consigo mesmo
        r = self.req("put", f"/api/compromissos/{livre_id}", {**base, "inicio": "2026-12-03T10:00", "fim": "2026-12-03T10:30", "status": "confirmado"})
        self.assertEqual(r.status_code, 200)
        # editar o das 9h conflita com o que foi forçado por cima dele
        r = self.req("put", f"/api/compromissos/{kid}", {**base, "status": "confirmado"})
        self.assertEqual(r.status_code, 409)
        # cancelar nunca é bloqueado por conflito
        r = self.req("put", f"/api/compromissos/{kid}", {**base, "status": "cancelado"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.req("delete", f"/api/compromissos/{kid}").status_code, 200)

    def test_resumo(self):
        self.req("post", "/api/compromissos", {"titulo": "Reunião", "inicio": "2026-12-02T08:00", "fim": "2026-12-02T09:00"})
        r = self.c.get("/api/resumo?hoje=2026-12-02").json
        self.assertEqual(len(r["hoje"]), 1)
        self.assertEqual(r["proximos7dias"], 1)
        self.assertIn("a_receber", r)

    def test_isolamento_entre_usuarios(self):
        cid = self.req("post", "/api/contatos", {"nome": "Privado"}).json["id"]
        kid = self.req("post", "/api/compromissos", {"titulo": "X", "inicio": "2026-12-05T08:00", "fim": "2026-12-05T09:00"}).json["id"]
        # segundo usuário (cadastro liberado para o teste)
        self.app.config["REGISTRO_ABERTO"] = True
        outro = self.app.test_client()
        t = self.token(outro)
        r = outro.post("/api/auth/registro", json={"nome": "B", "email": "b@b.com", "senha": "12345678"}, headers={"X-CSRF-Token": t})
        self.assertEqual(r.status_code, 201)
        t = self.token(outro)
        h = {"X-CSRF-Token": t}
        self.assertEqual(outro.get("/api/contatos").json, [])
        self.assertEqual(outro.put(f"/api/contatos/{cid}", json={"nome": "Hack"}, headers=h).status_code, 404)
        self.assertEqual(outro.delete(f"/api/compromissos/{kid}", headers=h).status_code, 404)
        self.assertEqual(outro.get("/api/compromissos?de=2026-12-05&ate=2026-12-05").json, [])
        # usar contato de outro usuário num compromisso também falha
        r = outro.post("/api/compromissos", json={"contato_id": cid, "inicio": "2026-12-06T08:00", "fim": "2026-12-06T09:00"}, headers=h)
        self.assertEqual(r.status_code, 404)


class TestClinica(Base):
    def setUp(self):
        super().setUp()
        self.entrar()

    def test_fluxo_paciente_completo(self):
        proc = self.req("post", "/api/procedimentos", {"nome": "Limpeza", "valor": "150,50"})
        self.assertEqual(proc.status_code, 201)
        self.assertEqual(self.c.get("/api/procedimentos").json[0]["valor"], 150.5)

        r = self.req("post", "/api/pacientes", {"nome": "Carlos", "telefone": "11999998888", "alergias": "Penicilina", "data_nascimento": "1990-05-10"})
        self.assertEqual(r.status_code, 201)
        pid = r.json["id"]
        # o paciente também aparece como contato na agenda
        contatos = self.c.get("/api/contatos").json
        self.assertEqual(contatos[0]["paciente_id"], pid)

        a = self.req("post", f"/api/pacientes/{pid}/atendimentos", {"procedimento_id": proc.json["id"], "dente": "16", "valor": 150.5, "data": "2026-12-01"})
        self.assertEqual(a.status_code, 201)
        pac = self.c.get(f"/api/pacientes/{pid}").json
        self.assertEqual(pac["devido"], 150.5)
        self.assertEqual(self.c.get("/api/resumo?hoje=2026-12-02").json["a_receber"], 150.5)

        self.assertTrue(self.req("post", f"/api/atendimentos/{a.json['id']}/pago").json["pago"])
        self.assertEqual(self.c.get(f"/api/pacientes/{pid}").json["devido"], 0)

        lista = self.c.get(f"/api/pacientes/{pid}/atendimentos").json
        self.assertEqual(lista[0]["descricao"], "Limpeza")  # herdou o nome do procedimento

        # promover contato existente
        cid = self.req("post", "/api/contatos", {"nome": "Beatriz"}).json["id"]
        self.assertEqual(self.req("post", "/api/pacientes", {"contato_id": cid}).status_code, 201)
        self.assertEqual(self.req("post", "/api/pacientes", {"contato_id": cid}).status_code, 409)

        # remover ficha mantém o contato
        self.assertEqual(self.req("delete", f"/api/pacientes/{pid}").status_code, 200)
        self.assertEqual(len(self.c.get("/api/contatos").json), 2)
        self.assertEqual(self.c.get(f"/api/pacientes/{pid}/atendimentos").status_code, 404)

    def test_agenda_mostra_paciente(self):
        pid = self.req("post", "/api/pacientes", {"nome": "Paula"}).json["id"]
        cid = self.c.get(f"/api/pacientes/{pid}").json["contato_id"]
        self.req("post", "/api/compromissos", {"contato_id": cid, "inicio": "2026-12-03T14:00", "fim": "2026-12-03T14:30"})
        k = self.c.get("/api/compromissos?de=2026-12-03&ate=2026-12-03").json[0]
        self.assertEqual(k["paciente_id"], pid)

    def test_valores_invalidos(self):
        self.assertEqual(self.req("post", "/api/procedimentos", {"nome": "X", "valor": "abc"}).status_code, 400)
        self.assertEqual(self.req("post", "/api/procedimentos", {"nome": "X", "valor": -5}).status_code, 400)


class TestModuloDesligado(Base):
    clinica = False

    def test_sem_clinica(self):
        self.entrar()
        self.assertEqual(self.c.get("/api/pacientes").status_code, 404)
        self.assertNotIn("a_receber", self.c.get("/api/resumo?hoje=2026-12-02").json)
        self.assertNotIn("Pacientes", self.c.get("/").get_data(as_text=True))
        # a agenda continua funcionando
        self.assertEqual(self.req("post", "/api/contatos", {"nome": "Ok"}).status_code, 201)


if __name__ == "__main__":
    unittest.main()
