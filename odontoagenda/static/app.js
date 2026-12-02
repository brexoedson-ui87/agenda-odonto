(() => {
  'use strict';
  const CSRF = document.querySelector('meta[name=csrf]').content;
  const CLINICA = document.body.dataset.clinica === '1';
  const $ = (s, el = document) => el.querySelector(s);
  const conteudo = $('#conteudo');

  /* ---------- utilidades ---------- */
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const pad = (n) => String(n).padStart(2, '0');
  const isoData = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const isoHora = (d) => `${isoData(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const hhmm = (iso) => iso.slice(11, 16);
  const brData = (iso) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '');
  const dinheiro = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  const DIAS = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'];
  const STATUS = { agendado: 'Agendado', confirmado: 'Confirmado', concluido: 'Concluído', cancelado: 'Cancelado' };

  function digitos(t) { return String(t || '').replace(/\D/g, ''); }
  function linkWhats(tel) {
    let d = digitos(tel);
    if (d.length < 10) return '';
    if (d.length <= 11) d = '55' + d;
    return `https://wa.me/${d}`;
  }

  function aviso(msg, erro = false) {
    const el = document.createElement('div');
    el.className = 'aviso' + (erro ? ' erro' : '');
    el.textContent = msg;
    $('#avisos').appendChild(el);
    setTimeout(() => el.remove(), erro ? 5000 : 2800);
  }

  async function api(url, metodo = 'GET', corpo) {
    const r = await fetch(url, {
      method: metodo,
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': CSRF },
      credentials: 'same-origin',
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    });
    const dados = await r.json().catch(() => ({}));
    if (r.status === 401) { location.href = '/login'; throw new Error('Sessão expirada'); }
    if (!r.ok) { const e = new Error(dados.erro || 'Erro inesperado'); e.status = r.status; e.dados = dados; throw e; }
    return dados;
  }

  /* ---------- modal e formulários ---------- */
  const fundo = $('#modal-fundo');
  const modal = $('#modal');
  function abrirModal(html, largo = false) {
    modal.className = 'modal' + (largo ? ' largo' : '');
    modal.innerHTML = html;
    fundo.hidden = false;
    const primeiro = modal.querySelector('input:not([type=hidden]), select, textarea');
    if (primeiro) primeiro.focus();
  }
  function fecharModal() { fundo.hidden = true; modal.innerHTML = ''; }
  fundo.addEventListener('mousedown', (e) => { if (e.target === fundo) fecharModal(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !fundo.hidden) fecharModal(); });

  function htmlCampo(c) {
    const v = c.valor ?? '';
    const id = `f_${c.nome}`;
    if (c.tipo === 'check') {
      return `<label class="campo-check"><input type="checkbox" id="${id}" name="${c.nome}" ${v ? 'checked' : ''}> <span>${esc(c.rotulo)}</span></label>`;
    }
    let entrada;
    if (c.tipo === 'select') {
      entrada = `<select id="${id}" name="${c.nome}">${c.opcoes.map(([val, rot]) => `<option value="${esc(val)}" ${String(val) === String(v) ? 'selected' : ''}>${esc(rot)}</option>`).join('')}</select>`;
    } else if (c.tipo === 'textarea') {
      entrada = `<textarea id="${id}" name="${c.nome}" maxlength="${c.max || 1000}">${esc(v)}</textarea>`;
    } else {
      entrada = `<input id="${id}" name="${c.nome}" type="${c.tipo || 'text'}" value="${esc(v)}" ${c.step ? `step="${c.step}"` : ''} ${c.min !== undefined ? `min="${c.min}"` : ''} ${c.placeholder ? `placeholder="${esc(c.placeholder)}"` : ''} ${c.obrigatorio ? 'required' : ''}>`;
    }
    return `<label class="campo" for="${id}"><span>${esc(c.rotulo)}${c.obrigatorio ? ' *' : ''}</span>${entrada}</label>`;
  }

  /** Abre um formulário. cfg: {titulo, campos:[[...]] (linhas), salvar(dados, form), excluir?, aviso?, extra?, rotuloSalvar?} */
  function formulario(cfg) {
    const linhas = cfg.campos.map((l) => {
      const arr = Array.isArray(l) ? l : [l];
      const corpo = arr.map(htmlCampo).join('');
      return arr.length > 1 ? `<div class="grade2">${corpo}</div>` : corpo;
    }).join('');
    abrirModal(`<h3>${esc(cfg.titulo)}</h3>
      <form novalidate>
        <div class="msg-form">${cfg.aviso || ''}</div>
        ${linhas}
        <p class="erro-form" hidden></p>
        <div class="modal-rodape">
          ${cfg.excluir ? '<button type="button" class="btn btn-perigo esq" data-excluir>Excluir</button>' : ''}
          <button type="button" class="btn" data-cancelar>Cancelar</button>
          <button type="submit" class="btn btn-primario">${cfg.rotuloSalvar || 'Salvar'}</button>
        </div>
      </form>`);
    const form = $('form', modal);
    const erro = $('.erro-form', form);
    const planos = cfg.campos.flat();
    const ler = () => {
      const d = {};
      for (const c of planos) {
        const el = form.elements[c.nome];
        d[c.nome] = c.tipo === 'check' ? el.checked : el.value;
      }
      return d;
    };
    $('[data-cancelar]', form).addEventListener('click', fecharModal);
    if (cfg.excluir) {
      $('[data-excluir]', form).addEventListener('click', async () => {
        if (!confirm(cfg.confirmaExcluir || 'Excluir este registro?')) return;
        try { await cfg.excluir(); fecharModal(); } catch (e) { erro.textContent = e.message; erro.hidden = false; }
      });
    }
    if (cfg.aoMontar) cfg.aoMontar(form);
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      erro.hidden = true;
      const botao = $('[type=submit]', form);
      botao.disabled = true;
      try {
        await cfg.salvar(ler(), form);
        fecharModal();
      } catch (e) {
        if (e.status === 409 && e.dados && e.dados.conflitos && cfg.aoConflito) {
          cfg.aoConflito(e.dados.conflitos, form);
        } else {
          erro.textContent = e.message; erro.hidden = false;
        }
      } finally { botao.disabled = false; }
    });
    return form;
  }

  /* ---------- roteador ---------- */
  const views = { inicio: viewInicio, agenda: viewAgenda, contatos: viewContatos };
  if (CLINICA) { views.pacientes = viewPacientes; views.procedimentos = viewProcedimentos; }
  let recarregar = () => {};

  function rotear() {
    const nome = (location.hash || '#inicio').slice(1);
    const v = views[nome] ? nome : 'inicio';
    document.querySelectorAll('#menu a').forEach((a) => a.classList.toggle('ativo', a.dataset.v === v));
    recarregar = () => views[v]();
    conteudo.innerHTML = '<p class="vazio">Carregando…</p>';
    views[v]().catch((e) => { conteudo.innerHTML = `<p class="vazio"><b>Algo deu errado</b>${esc(e.message)}</p>`; });
  }
  window.addEventListener('hashchange', rotear);
  $('#btn-sair').addEventListener('click', async () => {
    await api('/api/auth/logout', 'POST').catch(() => {});
    location.href = '/login';
  });

  /* ---------- INÍCIO ---------- */
  async function viewInicio() {
    const r = await api(`/api/resumo?hoje=${isoData(new Date())}`);
    const hojeTxt = new Date().toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' });
    const cartoes = [
      ['Compromissos hoje', r.hoje.length],
      ['Próximos 7 dias', r.proximos7dias],
      ['Contatos', r.contatos],
    ];
    if (CLINICA) { cartoes.push(['Pacientes', r.pacientes]); cartoes.push(['A receber', dinheiro(r.a_receber)]); }
    conteudo.innerHTML = `
      <div class="topo"><div><h2>Olá! 👋</h2><div class="sub">${esc(hojeTxt)}</div></div>
        <div class="acoes"><button class="btn btn-primario" id="b-novo">+ Novo compromisso</button>
        <button class="btn so-mobile" id="b-sair2">Sair</button></div></div>
      <div class="cartoes">${cartoes.map(([t, n]) => `<div class="cartao-num"><small>${t}</small><strong>${n}</strong></div>`).join('')}</div>
      <div class="card"><h3 style="margin-bottom:6px">Agenda de hoje</h3>
        ${r.hoje.length ? `<ul class="lista-simples">${r.hoje.map((k) => {
          const w = linkWhats(k.contato_telefone);
          return `<li><span class="hora">${hhmm(k.inicio)}–${hhmm(k.fim)}</span>
            <div class="grow"><b>${esc(k.contato_nome || k.titulo)}</b><div class="sub">${esc(k.contato_nome && k.titulo ? k.titulo : '')}</div></div>
            <span class="etiqueta ${k.status}">${STATUS[k.status]}</span>
            ${w ? `<a class="btn btn-pequeno" target="_blank" rel="noopener" href="${w}">WhatsApp</a>` : ''}</li>`;
        }).join('')}</ul>` : '<p class="vazio"><b>Dia livre</b>Nenhum compromisso para hoje.</p>'}
      </div>`;
    $('#b-novo').addEventListener('click', () => formCompromisso({ inicio: arredonda(new Date()) }));
    $('#b-sair2').addEventListener('click', () => $('#btn-sair').click());
  }

  /* ---------- AGENDA ---------- */
  const H_INI = 7, H_FIM = 20, PX = 56;
  let semana = inicioSemana(new Date());
  function inicioSemana(d) {
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
    return x;
  }
  function arredonda(d, passo = 30) {
    const x = new Date(d);
    x.setMinutes(Math.round(x.getMinutes() / passo) * passo, 0, 0);
    return x;
  }
  const minutos = (iso) => Number(iso.slice(11, 13)) * 60 + Number(iso.slice(14, 16));

  function distribuir(evs) {
    evs.sort((a, b) => a.s - b.s || a.e - b.e);
    const saida = []; let grupo = [], fimGrupo = 0;
    const fechar = () => { const n = Math.max(...grupo.map((g) => g.faixa)) + 1; grupo.forEach((g) => { g.faixas = n; }); saida.push(...grupo); grupo = []; };
    for (const e of evs) {
      if (grupo.length && e.s >= fimGrupo) fechar();
      const usadas = new Set(grupo.filter((g) => g.e > e.s).map((g) => g.faixa));
      let f = 0; while (usadas.has(f)) f++;
      e.faixa = f; grupo.push(e); fimGrupo = Math.max(fimGrupo, e.e);
    }
    if (grupo.length) fechar();
    return saida;
  }

  async function viewAgenda() {
    const fim = new Date(semana); fim.setDate(fim.getDate() + 6);
    const lista = await api(`/api/compromissos?de=${isoData(semana)}&ate=${isoData(fim)}`);
    const hojeIso = isoData(new Date());
    const dias = Array.from({ length: 7 }, (_, i) => { const d = new Date(semana); d.setDate(d.getDate() + i); return d; });
    const titulo = `${dias[0].toLocaleDateString('pt-BR', { day: 'numeric', month: 'short' })} – ${dias[6].toLocaleDateString('pt-BR', { day: 'numeric', month: 'short', year: 'numeric' })}`;

    const horas = Array.from({ length: H_FIM - H_INI }, (_, i) => `<div>${pad(H_INI + i)}:00</div>`).join('');
    const colunas = dias.map((d) => {
      const iso = isoData(d);
      const evs = distribuir(lista.filter((k) => k.inicio.slice(0, 10) === iso).map((k) => ({ k, s: minutos(k.inicio), e: Math.max(minutos(k.fim), minutos(k.inicio) + 20) })));
      const html = evs.map(({ k, s, e, faixa, faixas }) => {
        const top = Math.max(0, (s - H_INI * 60) / 60 * PX);
        const alt = Math.max(22, (e - s) / 60 * PX - 2);
        const larg = 100 / faixas;
        return `<div class="evento ${k.status}" data-id="${k.id}" style="top:${top}px;height:${alt}px;left:calc(${faixa * larg}% + 2px);width:calc(${larg}% - 4px)" title="${esc(k.contato_nome || k.titulo)}">
          <b>${hhmm(k.inicio)} ${esc(k.contato_nome || k.titulo)}</b>${k.contato_nome && k.titulo ? esc(k.titulo) : ''}</div>`;
      }).join('');
      let agora = '';
      if (iso === hojeIso) {
        const n = new Date(); const m = n.getHours() * 60 + n.getMinutes();
        if (m >= H_INI * 60 && m <= H_FIM * 60) agora = `<div class="agora" style="top:${(m - H_INI * 60) / 60 * PX}px"></div>`;
      }
      return `<div class="sem-dia ${iso === hojeIso ? 'hoje' : ''}" data-dia="${iso}" style="height:${(H_FIM - H_INI) * PX}px">${agora}${html}</div>`;
    }).join('');

    conteudo.innerHTML = `
      <div class="topo"><h2>Agenda</h2>
        <div class="acoes">
          <button class="btn" id="s-ant" aria-label="Semana anterior">‹</button>
          <button class="btn" id="s-hoje">Hoje</button>
          <button class="btn" id="s-prox" aria-label="Próxima semana">›</button>
          <b style="min-width:170px;text-align:center">${esc(titulo)}</b>
          <button class="btn btn-primario" id="b-novo">+ Novo</button>
        </div></div>
      <div class="semana">
        <div class="sem-cab"><div></div>${dias.map((d, i) => `<div class="${isoData(d) === hojeIso ? 'hoje' : ''}">${DIAS[i]}<b>${d.getDate()}</b></div>`).join('')}</div>
        <div class="sem-corpo"><div class="sem-horas">${horas}</div>${colunas}</div>
      </div>
      <p class="sub" style="margin-top:8px">Dica: clique em um horário vazio para agendar, ou em um compromisso para editar.</p>`;

    const mover = (n) => { semana = new Date(semana); semana.setDate(semana.getDate() + n); recarregar(); };
    $('#s-ant').onclick = () => mover(-7);
    $('#s-prox').onclick = () => mover(7);
    $('#s-hoje').onclick = () => { semana = inicioSemana(new Date()); recarregar(); };
    $('#b-novo').onclick = () => formCompromisso({ inicio: arredonda(new Date()) });
    conteudo.querySelectorAll('.sem-dia').forEach((col) => col.addEventListener('click', (ev) => {
      const ev2 = ev.target.closest('.evento');
      if (ev2) { formCompromisso(lista.find((k) => String(k.id) === ev2.dataset.id)); return; }
      const y = ev.clientY - col.getBoundingClientRect().top;
      const m = Math.floor((y / PX * 60 + H_INI * 60) / 30) * 30;
      const [a, mes, dia] = col.dataset.dia.split('-').map(Number);
      formCompromisso({ inicio: new Date(a, mes - 1, dia, Math.floor(m / 60), m % 60) });
    }));
  }

  async function formCompromisso(base) {
    const contatos = await api('/api/contatos');
    const existente = base && base.id ? base : null;
    let ini, fim;
    if (existente) { ini = existente.inicio; fim = existente.fim; }
    else { const d = base.inicio; ini = isoHora(d); fim = isoHora(new Date(d.getTime() + 30 * 60000)); }
    const opcoes = [['', '— Sem contato —'], ...contatos.map((c) => [c.id, c.nome])];
    let forcar = false;
    formulario({
      titulo: existente ? 'Editar compromisso' : 'Novo compromisso',
      campos: [
        { nome: 'contato_id', rotulo: 'Contato', tipo: 'select', opcoes, valor: existente ? existente.contato_id || '' : '' },
        { nome: 'titulo', rotulo: 'Título / motivo', placeholder: 'Ex.: Limpeza, avaliação, retorno', valor: existente ? existente.titulo : '' },
        [{ nome: 'inicio', rotulo: 'Início', tipo: 'datetime-local', valor: ini, obrigatorio: true },
         { nome: 'fim', rotulo: 'Término', tipo: 'datetime-local', valor: fim, obrigatorio: true }],
        { nome: 'status', rotulo: 'Situação', tipo: 'select', opcoes: Object.entries(STATUS), valor: existente ? existente.status : 'agendado' },
        { nome: 'observacoes', rotulo: 'Observações', tipo: 'textarea', valor: existente ? existente.observacoes : '' },
      ],
      excluir: existente ? async () => { await api(`/api/compromissos/${existente.id}`, 'DELETE'); aviso('Compromisso excluído'); recarregar(); } : null,
      aoMontar(form) {
        // Ao mudar o início, o término acompanha mantendo a duração.
        let ultimo = new Date(form.elements.inicio.value).getTime();
        form.elements.inicio.addEventListener('change', () => {
          const novo = new Date(form.elements.inicio.value).getTime();
          if (isNaN(novo) || isNaN(ultimo)) return;
          const f = new Date(form.elements.fim.value).getTime();
          if (!isNaN(f)) form.elements.fim.value = isoHora(new Date(f + (novo - ultimo)));
          ultimo = novo;
        });
      },
      async salvar(d) {
        const corpo = { ...d, contato_id: d.contato_id || null, forcar };
        if (existente) await api(`/api/compromissos/${existente.id}`, 'PUT', corpo);
        else await api('/api/compromissos', 'POST', corpo);
        aviso('Compromisso salvo');
        recarregar();
      },
      aoConflito(conflitos, form) {
        forcar = true;
        $('.msg-form', form).innerHTML = `<div class="alerta-conflito"><b>⚠ Horário ocupado:</b> ${conflitos.map((c) => `${hhmm(c.inicio)}–${hhmm(c.fim)} ${esc(c.contato_nome || c.titulo)}`).join('; ')}.<br>Clique em <b>Salvar</b> de novo para agendar mesmo assim.</div>`;
      },
    });
  }

  /* ---------- CONTATOS ---------- */
  function ligarBusca(input, carregar) {
    let t;
    input.addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => carregar(input.value.trim()), 250); });
  }

  async function viewContatos() {
    conteudo.innerHTML = `
      <div class="topo"><h2>Contatos</h2>
        <div class="acoes"><input class="busca" id="busca" type="search" placeholder="Buscar nome, telefone ou e-mail" style="width:260px">
        <button class="btn btn-primario" id="b-novo">+ Novo contato</button></div></div>
      <div class="card" id="lista"></div>`;
    const carregar = async (q = '') => {
      const lista = await api(`/api/contatos?q=${encodeURIComponent(q)}`);
      $('#lista').innerHTML = lista.length ? `<table class="tabela"><thead><tr><th>Nome</th><th>Telefone</th><th class="oculta-mobile">E-mail</th><th></th></tr></thead><tbody>
        ${lista.map((c) => {
          const w = linkWhats(c.telefone);
          return `<tr class="clicavel" data-id="${c.id}"><td><b>${esc(c.nome)}</b> ${c.paciente_id ? '<span class="etiqueta">paciente</span>' : ''}</td>
            <td>${esc(c.telefone)}</td><td class="oculta-mobile">${esc(c.email)}</td>
            <td class="acoes">${w ? `<a class="btn btn-pequeno" target="_blank" rel="noopener" href="${w}" data-sem>WhatsApp</a> ` : ''}<button class="btn btn-pequeno" data-agendar>Agendar</button></td></tr>`;
        }).join('')}</tbody></table>`
        : '<p class="vazio"><b>Nenhum contato</b>Clique em “Novo contato” para começar.</p>';
      $('#lista').querySelectorAll('tr.clicavel').forEach((tr) => tr.addEventListener('click', (ev) => {
        const c = lista.find((x) => String(x.id) === tr.dataset.id);
        if (ev.target.closest('[data-sem]')) return;
        if (ev.target.closest('[data-agendar]')) { formCompromissoComContato(c); return; }
        formContato(c, () => carregar($('#busca').value.trim()));
      }));
    };
    ligarBusca($('#busca'), carregar);
    $('#b-novo').onclick = () => formContato(null, () => carregar($('#busca').value.trim()));
    await carregar();
  }

  async function formCompromissoComContato(c) {
    await formCompromisso({ inicio: arredonda(new Date()) });
    const sel = $('[name=contato_id]', modal);
    if (sel) sel.value = String(c.id);
  }

  function camposContato(c) {
    return [
      { nome: 'nome', rotulo: 'Nome', valor: c ? c.nome : '', obrigatorio: true },
      [{ nome: 'telefone', rotulo: 'Telefone / WhatsApp', tipo: 'tel', valor: c ? c.telefone : '', placeholder: '(11) 91234-5678' },
       { nome: 'email', rotulo: 'E-mail', tipo: 'email', valor: c ? c.email : '' }],
      { nome: 'observacoes', rotulo: 'Observações', tipo: 'textarea', valor: c ? c.observacoes : '' },
    ];
  }

  function formContato(c, depois) {
    formulario({
      titulo: c ? 'Editar contato' : 'Novo contato',
      campos: camposContato(c),
      confirmaExcluir: c && c.paciente_id ? 'Este contato é um paciente. Excluir também apaga a ficha clínica e os atendimentos. Continuar?' : 'Excluir este contato?',
      excluir: c ? async () => { await api(`/api/contatos/${c.id}`, 'DELETE'); aviso('Contato excluído'); depois(); } : null,
      async salvar(d) {
        if (c) await api(`/api/contatos/${c.id}`, 'PUT', d); else await api('/api/contatos', 'POST', d);
        aviso('Contato salvo'); depois();
      },
    });
  }

  /* ---------- PACIENTES (módulo clínico) ---------- */
  async function viewPacientes() {
    conteudo.innerHTML = `
      <div class="topo"><h2>Pacientes</h2>
        <div class="acoes"><input class="busca" id="busca" type="search" placeholder="Buscar paciente" style="width:240px">
        <button class="btn btn-primario" id="b-novo">+ Novo paciente</button></div></div>
      <div class="card" id="lista"></div>`;
    const carregar = async (q = '') => {
      const lista = await api(`/api/pacientes?q=${encodeURIComponent(q)}`);
      $('#lista').innerHTML = lista.length ? `<table class="tabela"><thead><tr><th>Paciente</th><th class="oculta-mobile">Convênio</th><th class="oculta-mobile">Último atendimento</th><th>Saldo</th></tr></thead><tbody>
        ${lista.map((p) => `<tr class="clicavel" data-id="${p.id}"><td><b>${esc(p.nome)}</b><div class="sub">${esc(p.telefone)}</div></td>
          <td class="oculta-mobile">${esc(p.convenio) || '—'}</td><td class="oculta-mobile">${brData(p.ultimo_atendimento) || '—'}</td>
          <td>${p.devido > 0 ? `<span class="etiqueta devendo">${dinheiro(p.devido)}</span>` : '<span class="etiqueta pago">em dia</span>'}</td></tr>`).join('')}</tbody></table>`
        : '<p class="vazio"><b>Nenhum paciente</b>Cadastre o primeiro ou transforme um contato em paciente.</p>';
      $('#lista').querySelectorAll('tr.clicavel').forEach((tr) => tr.addEventListener('click', () => fichaPaciente(Number(tr.dataset.id), () => carregar($('#busca').value.trim()))));
    };
    ligarBusca($('#busca'), carregar);
    $('#b-novo').onclick = () => novoPaciente(() => carregar());
    await carregar();
  }

  async function novoPaciente(depois) {
    const contatos = (await api('/api/contatos')).filter((c) => !c.paciente_id);
    abrirModal(`<h3>Novo paciente</h3>
      <p class="sub">Escolha um contato já existente ou cadastre uma pessoa nova.</p>
      <div class="modal-rodape" style="justify-content:flex-start;flex-wrap:wrap">
        <button class="btn btn-primario" data-novo>Cadastrar pessoa nova</button>
        ${contatos.length ? '<button class="btn" data-existente>Usar um contato existente</button>' : ''}
        <button class="btn esq" data-cancelar style="margin-left:auto">Cancelar</button></div>`);
    $('[data-cancelar]', modal).onclick = fecharModal;
    $('[data-novo]', modal).onclick = () => formPaciente(null, depois);
    const ex = $('[data-existente]', modal);
    if (ex) ex.onclick = () => formulario({
      titulo: 'Transformar contato em paciente',
      campos: [{ nome: 'contato_id', rotulo: 'Contato', tipo: 'select', opcoes: contatos.map((c) => [c.id, c.nome]) },
        { nome: 'data_nascimento', rotulo: 'Data de nascimento', tipo: 'date' }, { nome: 'convenio', rotulo: 'Convênio' }],
      async salvar(d) { const r = await api('/api/pacientes', 'POST', d); aviso('Paciente criado'); depois(); fichaPaciente(r.id, depois); },
    });
  }

  function formPaciente(p, depois) {
    formulario({
      titulo: p ? 'Editar paciente' : 'Novo paciente',
      campos: [
        ...camposContato(p).slice(0, 2),
        [{ nome: 'data_nascimento', rotulo: 'Nascimento', tipo: 'date', valor: p ? p.data_nascimento : '' },
         { nome: 'convenio', rotulo: 'Convênio', valor: p ? p.convenio : '' }],
        { nome: 'alergias', rotulo: 'Alergias / medicamentos de uso contínuo', tipo: 'textarea', max: 500, valor: p ? p.alergias : '' },
        { nome: 'historico', rotulo: 'Histórico clínico', tipo: 'textarea', max: 3000, valor: p ? p.historico : '' },
        { nome: 'observacoes', rotulo: 'Observações gerais', tipo: 'textarea', valor: p ? p.observacoes : '' },
      ],
      excluir: p ? async () => { await api(`/api/pacientes/${p.id}`, 'DELETE'); aviso('Ficha removida (o contato continua na agenda)'); depois(); } : null,
      confirmaExcluir: 'Remover a ficha clínica e TODOS os atendimentos deste paciente? O contato continuará na agenda.',
      async salvar(d) {
        if (p) { await api(`/api/pacientes/${p.id}`, 'PUT', d); aviso('Paciente salvo'); depois(); }
        else { const r = await api('/api/pacientes', 'POST', d); aviso('Paciente cadastrado'); depois(); fichaPaciente(r.id, depois); }
      },
    });
  }

  async function fichaPaciente(id, depois) {
    const [p, atend, procs] = await Promise.all([api(`/api/pacientes/${id}`), api(`/api/pacientes/${id}/atendimentos`), api('/api/procedimentos')]);
    const w = linkWhats(p.telefone);
    abrirModal(`
      <div class="topo" style="margin-bottom:10px"><h3 style="margin:0">${esc(p.nome)}</h3>
        <div class="acoes">${w ? `<a class="btn btn-pequeno" target="_blank" rel="noopener" href="${w}">WhatsApp</a>` : ''}
        <button class="btn btn-pequeno" data-agendar>Agendar</button>
        <button class="btn btn-pequeno" data-editar>Editar ficha</button>
        <button class="btn btn-pequeno" data-fechar>Fechar</button></div></div>
      <div class="ficha">
        <div>
          <h4>Dados</h4>
          <div class="dado"><small>Telefone</small>${esc(p.telefone) || '—'}</div>
          <div class="dado"><small>E-mail</small>${esc(p.email) || '—'}</div>
          <div class="dado"><small>Nascimento</small>${brData(p.data_nascimento) || '—'}</div>
          <div class="dado"><small>Convênio</small>${esc(p.convenio) || '—'}</div>
          <div class="dado ${p.alergias ? 'alerta' : ''}"><small>Alergias / medicamentos</small><b>${esc(p.alergias) || '—'}</b></div>
          <div class="dado"><small>Histórico clínico</small>${esc(p.historico) || '—'}</div>
          <div class="dado"><small>Saldo a receber</small><b>${dinheiro(p.devido)}</b></div>
        </div>
        <div>
          <div class="topo" style="margin-bottom:8px"><h4 style="margin:0">Atendimentos</h4><button class="btn btn-primario btn-pequeno" data-novo-at>+ Registrar</button></div>
          ${atend.length ? `<table class="tabela"><thead><tr><th>Data</th><th>Procedimento</th><th>Dente</th><th>Valor</th><th></th></tr></thead><tbody>
            ${atend.map((a) => `<tr class="clicavel" data-at="${a.id}"><td>${brData(a.data)}</td><td>${esc(a.descricao)}</td><td>${esc(a.dente) || '—'}</td><td>${dinheiro(a.valor)}</td>
              <td class="acoes"><button class="btn btn-pequeno" data-pago="${a.id}">${a.pago ? '✔ pago' : 'receber'}</button></td></tr>`).join('')}</tbody></table>`
            : '<p class="vazio">Nenhum atendimento registrado.</p>'}
        </div>
      </div>`, true);
    const reabrir = () => fichaPaciente(id, depois);
    $('[data-fechar]', modal).onclick = () => { fecharModal(); depois(); };
    $('[data-editar]', modal).onclick = () => formPaciente(p, depois);
    $('[data-agendar]', modal).onclick = async () => { fecharModal(); await formCompromissoComContato({ id: p.contato_id }); };
    $('[data-novo-at]', modal).onclick = () => formAtendimento(id, null, procs, reabrir);
    modal.querySelectorAll('[data-at]').forEach((tr) => tr.addEventListener('click', (ev) => {
      if (ev.target.closest('[data-pago]')) return;
      formAtendimento(id, atend.find((a) => String(a.id) === tr.dataset.at), procs, reabrir);
    }));
    modal.querySelectorAll('[data-pago]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/atendimentos/${b.dataset.pago}/pago`, 'POST'); reabrir();
    }));
  }

  function formAtendimento(pacienteId, a, procs, voltar) {
    formulario({
      titulo: a ? 'Editar atendimento' : 'Registrar atendimento',
      campos: [
        { nome: 'procedimento_id', rotulo: 'Procedimento (da tabela de preços)', tipo: 'select', valor: a ? a.procedimento_id || '' : '',
          opcoes: [['', '— Outro / descrever abaixo —'], ...procs.map((p) => [p.id, `${p.nome} — ${dinheiro(p.valor)}`])] },
        { nome: 'descricao', rotulo: 'Descrição', valor: a ? a.descricao : '' },
        [{ nome: 'data', rotulo: 'Data', tipo: 'date', valor: a ? a.data : isoData(new Date()), obrigatorio: true },
         { nome: 'dente', rotulo: 'Dente(s)', placeholder: 'Ex.: 16, 26', valor: a ? a.dente : '' }],
        { nome: 'valor', rotulo: 'Valor (R$)', tipo: 'number', step: '0.01', min: 0, valor: a ? a.valor : '' },
        { nome: 'pago', rotulo: 'Já foi pago', tipo: 'check', valor: a ? a.pago : false },
        { nome: 'observacoes', rotulo: 'Observações do atendimento', tipo: 'textarea', valor: a ? a.observacoes : '' },
      ],
      aoMontar(form) {
        form.elements.procedimento_id.addEventListener('change', () => {
          const p = procs.find((x) => String(x.id) === form.elements.procedimento_id.value);
          if (p) { form.elements.valor.value = p.valor; if (!form.elements.descricao.value) form.elements.descricao.value = p.nome; }
        });
      },
      excluir: a ? async () => { await api(`/api/atendimentos/${a.id}`, 'DELETE'); aviso('Atendimento excluído'); voltar(); } : null,
      async salvar(d) {
        const corpo = { ...d, procedimento_id: d.procedimento_id || null };
        if (a) await api(`/api/atendimentos/${a.id}`, 'PUT', corpo); else await api(`/api/pacientes/${pacienteId}/atendimentos`, 'POST', corpo);
        aviso('Atendimento salvo'); voltar();
      },
    });
  }

  /* ---------- PROCEDIMENTOS ---------- */
  async function viewProcedimentos() {
    conteudo.innerHTML = `<div class="topo"><h2>Procedimentos</h2><div class="acoes"><button class="btn btn-primario" id="b-novo">+ Novo procedimento</button></div></div>
      <div class="card" id="lista"></div>`;
    const carregar = async () => {
      const lista = await api('/api/procedimentos');
      $('#lista').innerHTML = lista.length ? `<table class="tabela"><thead><tr><th>Procedimento</th><th>Valor</th></tr></thead><tbody>
        ${lista.map((p) => `<tr class="clicavel" data-id="${p.id}"><td><b>${esc(p.nome)}</b></td><td>${dinheiro(p.valor)}</td></tr>`).join('')}</tbody></table>`
        : '<p class="vazio"><b>Tabela de preços vazia</b>Cadastre limpeza, restauração, canal… com os valores.</p>';
      $('#lista').querySelectorAll('tr.clicavel').forEach((tr) => tr.addEventListener('click', () => formProcedimento(lista.find((p) => String(p.id) === tr.dataset.id), carregar)));
    };
    $('#b-novo').onclick = () => formProcedimento(null, carregar);
    await carregar();
  }

  function formProcedimento(p, depois) {
    formulario({
      titulo: p ? 'Editar procedimento' : 'Novo procedimento',
      campos: [{ nome: 'nome', rotulo: 'Nome', valor: p ? p.nome : '', obrigatorio: true },
        { nome: 'valor', rotulo: 'Valor padrão (R$)', tipo: 'number', step: '0.01', min: 0, valor: p ? p.valor : '' }],
      excluir: p ? async () => { await api(`/api/procedimentos/${p.id}`, 'DELETE'); aviso('Procedimento excluído'); depois(); } : null,
      confirmaExcluir: 'Excluir este procedimento? Os atendimentos já registrados são mantidos.',
      async salvar(d) {
        if (p) await api(`/api/procedimentos/${p.id}`, 'PUT', d); else await api('/api/procedimentos', 'POST', d);
        aviso('Procedimento salvo'); depois();
      },
    });
  }

  rotear();
})();
