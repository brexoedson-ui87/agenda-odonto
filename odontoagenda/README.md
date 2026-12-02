# OdontoAgenda

Agenda de contatos com login por e-mail e senha, **já integrada** a um módulo de gestão de clínica odontológica (pacientes, procedimentos e atendimentos). O módulo clínico pode ser desligado e religado a qualquer momento sem perder dados.

## Como rodar

Requer Python 3.10+.

```bash
pip install -r requirements.txt
python app.py
```

Abra http://127.0.0.1:5000 e crie a primeira conta (aba **Criar conta**). Essa primeira conta é a administradora; depois dela o cadastro público fecha sozinho.

No Windows, dê dois cliques em `iniciar.bat`. No Linux/macOS, use `./iniciar.sh`.

## O que tem

**Agenda (sempre ativa)**
- Login por e-mail e senha, sessão de 10 horas, botão de sair
- Início com resumo do dia, contadores e atalho de WhatsApp
- Agenda semanal: clique num horário vazio para agendar, clique num compromisso para editar
- Aviso de conflito de horário (permite agendar mesmo assim)
- Contatos com busca, WhatsApp e botão "Agendar"
- Situações: agendado, confirmado, concluído, cancelado

**Clínica odontológica (módulo integrado)**
- Todo paciente é um contato com ficha clínica: nascimento, convênio, alergias, histórico
- Tabela de procedimentos com valores padrão
- Atendimentos por paciente: procedimento, dente(s), valor, pago ou a receber
- Saldo devedor por paciente e total a receber no início

## Ligar ou desligar o módulo clínico

```bash
MODULO_CLINICA=0 python app.py   # só agenda de contatos
MODULO_CLINICA=1 python app.py   # agenda + clínica (padrão)
```

As tabelas da clínica existem sempre no banco. Ao ligar o módulo depois, os contatos antigos já podem virar pacientes.

## Acoplar a outro sistema de gestão no futuro

- Banco: `instance/odontoagenda.db` (SQLite). Para um sistema maior, troque por PostgreSQL ou MySQL em `db.py`; o esquema é padrão SQL.
- API REST em JSON sob `/api/...` (contatos, compromissos, pacientes, procedimentos, atendimentos, resumo). Outro programa pode consumi-la.
- Cada módulo é um arquivo independente (`agenda.py`, `clinica.py`). Para novos módulos (estoque, financeiro, prontuário), crie `modulo.py` com um `Blueprint` e registre em `app.py`.

## Segurança já incluída

- Senhas com hash (Werkzeug/scrypt), nunca em texto puro
- Bloqueio de 10 minutos após 5 tentativas erradas de login
- Proteção CSRF em todas as gravações
- Cookie de sessão HttpOnly e SameSite, cabeçalhos CSP e anti-clickjacking
- Cada conta enxerga apenas os próprios dados

## Antes de usar em produção

- Use HTTPS e defina `HTTPS=1`
- Rode com um servidor de produção (`pip install waitress` e `waitress-serve --call app:create_app`) em vez do servidor de desenvolvimento
- Faça backup regular do arquivo `instance/odontoagenda.db`
- Dados de pacientes são dados de saúde, protegidos pela LGPD: restrinja o acesso ao servidor e ao backup
- Não há recuperação de senha por e-mail nem papéis de usuário (recepção x dentista); são os próximos passos naturais

## Variáveis de ambiente

| Variável | Efeito |
|---|---|
| `MODULO_CLINICA` | `0` desliga o módulo clínico (padrão `1`) |
| `REGISTRO_ABERTO` | `1` permite qualquer pessoa criar conta (padrão `0`) |
| `SECRET_KEY` | Chave da sessão (padrão: gerada em `instance/secret.key`) |
| `HTTPS` | `1` marca o cookie como Secure |
| `HOST`, `PORT` | Endereço e porta (padrão `127.0.0.1:5000`) |

## Testes

```bash
python -m unittest -v
```

## Publicar na internet (Render)

Esta versão inclui configuração para publicação no Render, usando Gunicorn e disco persistente para o banco SQLite.

1. Extraia o ZIP.
2. Envie a pasta `odontoagenda` para um repositório GitHub.
3. No Render, escolha **New + → Blueprint** e conecte o repositório.
4. Confirme a criação do serviço detectado pelo arquivo `render.yaml`.
5. Quando a implantação terminar, abra o endereço `https://...onrender.com`.
6. Crie a primeira conta; o cadastro público fecha automaticamente depois dela.

O banco será armazenado em `/var/data/odontoagenda.db`. Não exclua o disco persistente no Render, pois ele guarda os dados cadastrados.

### Importante sobre contas de funcionários

O sistema original já permite contas individuais, mas cada conta tem seus próprios dados isolados. Portanto, criar uma segunda conta **não** faz com que ela veja automaticamente a agenda e os pacientes da primeira. O compartilhamento de uma única clínica entre recepção e dentistas, com permissões por função, ainda precisa de uma etapa de desenvolvimento própria. Não cadastre dados reais de pacientes supondo que o compartilhamento entre contas já esteja ativo.

Antes de usar com pacientes reais, configure backups, controle o acesso ao painel de hospedagem e valide os procedimentos de segurança e LGPD.
