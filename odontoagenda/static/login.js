(() => {
  const csrf = document.querySelector('meta[name=csrf]').content;
  const form = document.getElementById('form-login');
  const erro = form.querySelector('.erro-form');
  const botao = form.querySelector('button[type=submit]');
  const campoNome = form.querySelector('.campo-nome');
  const dica = form.querySelector('.dica-senha');
  const senha = form.elements.senha;
  let modo = 'entrar';

  document.querySelectorAll('.aba').forEach((aba) => {
    aba.addEventListener('click', () => {
      modo = aba.dataset.modo;
      document.querySelectorAll('.aba').forEach((a) => a.classList.toggle('ativa', a === aba));
      const criar = modo === 'criar';
      campoNome.hidden = !criar;
      dica.hidden = !criar;
      senha.autocomplete = criar ? 'new-password' : 'current-password';
      botao.textContent = criar ? 'Criar conta' : 'Entrar';
      erro.hidden = true;
    });
  });

  form.querySelector('.ver-senha').addEventListener('click', () => {
    senha.type = senha.type === 'password' ? 'text' : 'password';
  });

  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    erro.hidden = true;
    const corpo = { email: form.elements.email.value, senha: senha.value };
    if (modo === 'criar') corpo.nome = form.elements.nome.value;
    if (!corpo.email || !corpo.senha) {
      erro.textContent = 'Preencha e-mail e senha.';
      erro.hidden = false;
      return;
    }
    botao.disabled = true;
    const rotulo = botao.textContent;
    botao.textContent = 'Aguarde…';
    try {
      const r = await fetch(modo === 'criar' ? '/api/auth/registro' : '/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        credentials: 'same-origin',
        body: JSON.stringify(corpo),
      });
      const dados = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(dados.erro || 'Não foi possível entrar.');
      location.href = '/';
    } catch (e) {
      erro.textContent = e.message;
      erro.hidden = false;
      botao.disabled = false;
      botao.textContent = rotulo;
    }
  });
})();
