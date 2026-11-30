/* Focuss: front-end em JS puro. Cada tela chama a API (/api/...) e desenha o HTML.
   Rotas por hash: #/entrar, #/hoje, #/materiais, #/rascunhos/<doc>, #/sessao, #/resumo,
   #/progresso, #/ajustes. Todo texto que vem da API passa por esc(). */
"use strict";

const tela = document.getElementById("tela");
const estado = { eu: null, sessao: null, resumo: null };

/* ---------- utilidades ---------- */
function esc(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

async function api(caminho, opcoes = {}) {
  const init = { method: opcoes.metodo || "GET", headers: {}, credentials: "same-origin" };
  if (opcoes.corpo instanceof FormData) init.body = opcoes.corpo;
  else if (opcoes.corpo !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opcoes.corpo);
  }
  const r = await fetch("/api" + caminho, init);
  if (r.status === 401 && !opcoes.semRedirecionar) {
    estado.eu = null;
    location.hash = "#/entrar";
    throw new Error("Faça login para continuar.");
  }
  if (r.status === 204) return null;
  const dados = await r.json().catch(() => null);
  if (!r.ok) {
    const detalhe = dados && dados.detail;
    const msg = typeof detalhe === "string" ? detalhe : "Algo deu errado. Tente de novo.";
    throw Object.assign(new Error(msg), { status: r.status });
  }
  return dados;
}

function aviso(texto) {
  const el = document.getElementById("aviso");
  el.textContent = texto;
  el.hidden = false;
  clearTimeout(aviso.t);
  aviso.t = setTimeout(() => { el.hidden = true; }, 3500);
}

const primeiroNome = (nome) => String(nome || "").trim().split(/\s+/)[0];
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;

/* ---------- moldura: menu, fichas, modo foco ---------- */
const ITENS_MENU = [
  ["hoje", "Hoje"], ["materiais", "Materiais"], ["progresso", "Progresso"], ["ajustes", "Ajustes"],
];

function desenharMoldura(rotaAtual) {
  const logado = Boolean(estado.eu);
  document.getElementById("app").classList.toggle("sem-menu", !logado);
  ["lateral", "topo", "menu-inferior"].forEach((id) => {
    document.getElementById(id).hidden = !logado;
  });
  if (!logado) return;
  const grupo = { rascunhos: "materiais", sessao: "hoje", resumo: "hoje" }[rotaAtual] || rotaAtual;
  const links = ITENS_MENU.map(([id, nome]) =>
    `<a href="#/${id}" class="${id === grupo ? "ativo" : ""}">${nome}</a>`).join("");
  document.getElementById("menu").innerHTML = links;
  document.getElementById("menu-inferior").innerHTML = links;
  const eu = estado.eu;
  document.getElementById("fichas").innerHTML =
    `<span class="ficha fogo" title="Sequência">🔥 ${eu.sequencia}<span class="so-pc"> ${eu.sequencia === 1 ? "dia" : "dias"}</span></span>` +
    `<span class="ficha xp" title="XP total">★ ${eu.xp_total}<span class="so-pc"> XP</span></span>` +
    `<span class="ficha nivel">Nível ${eu.nivel}</span>`;
  aplicarFoco(eu.modo_foco);
}

function aplicarFoco(ligado) {
  document.body.classList.toggle("foco", ligado);
  const chave = document.getElementById("chave-foco");
  chave.setAttribute("aria-checked", String(ligado));
  document.getElementById("chave-foco-texto").textContent = ligado ? "Ligado" : "Desligado";
}

async function alternarFoco() {
  if (!estado.eu) return;
  try {
    estado.eu = await api("/eu", { metodo: "PATCH", corpo: { modo_foco: !estado.eu.modo_foco } });
    aplicarFoco(estado.eu.modo_foco);
    aviso(estado.eu.modo_foco
      ? "Modo foco ligado: sem efeitos. O XP continua contando."
      : "Modo foco desligado.");
    if (location.hash === "#/ajustes") telas.ajustes();
  } catch (e) { aviso(e.message); }
}
document.getElementById("chave-foco").addEventListener("click", alternarFoco);

async function atualizarEu() {
  estado.eu = await api("/eu", { semRedirecionar: true }).catch(() => null);
  return estado.eu;
}

/* ---------- roteador ---------- */
async function rotear() {
  const [rota, parametro] = (location.hash.replace(/^#\//, "") || "hoje").split("/");
  if (!estado.eu && rota !== "entrar") {
    await atualizarEu();
    if (!estado.eu) { location.hash = "#/entrar"; return; }
  }
  desenharMoldura(rota);
  const tela_ = telas[rota] || telas.hoje;
  try {
    await tela_(parametro);
  } catch (e) {
    if (e.status !== 401) tela.innerHTML = `<div class="cartao vazio"><p class="erro-texto">${esc(e.message)}</p></div>`;
  }
  tela.focus({ preventScroll: true });
}
window.addEventListener("hashchange", rotear);

/* ---------- telas ---------- */
const telas = {};

telas.entrar = function () {
  estado.eu = null;
  desenharMoldura("entrar");
  let modo = "entrar";
  const desenhar = (erro = "") => {
    tela.innerHTML = `
      <div class="entrar"><form class="cartao" id="form-entrar">
        <div class="marca">Focu<span>ss</span></div>
        <p class="nota">Estude seus PDFs em sessões curtas, no seu ritmo.</p>
        <div class="abas">
          <button type="button" data-modo="entrar" class="${modo === "entrar" ? "ativa" : ""}">Entrar</button>
          <button type="button" data-modo="cadastro" class="${modo === "cadastro" ? "ativa" : ""}">Criar conta</button>
        </div>
        ${modo === "cadastro" ? `<label class="campo"><span>Nome</span><input id="nome" autocomplete="name" required></label>` : ""}
        <label class="campo"><span>E-mail</span><input id="email" type="email" autocomplete="email" required></label>
        <label class="campo"><span>Senha</span><input id="senha" type="password" minlength="8"
          autocomplete="${modo === "cadastro" ? "new-password" : "current-password"}" required></label>
        ${modo === "cadastro" ? `<p class="nota">Pelo menos 8 caracteres.</p>` : ""}
        <p class="erro-texto" id="erro-entrar">${esc(erro)}</p>
        <button class="botao roxo cheio">${modo === "entrar" ? "Entrar" : "Criar conta"}</button>
      </form></div>`;
    tela.querySelectorAll("[data-modo]").forEach((b) => b.addEventListener("click", () => {
      modo = b.dataset.modo; desenhar();
    }));
    tela.querySelector("form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const corpo = { email: val("email"), senha: val("senha") };
      if (modo === "cadastro") corpo.nome = val("nome");
      try {
        estado.eu = await api(modo === "entrar" ? "/login" : "/cadastro",
          { metodo: "POST", corpo, semRedirecionar: true });
        location.hash = modo === "entrar" ? "#/hoje" : "#/materiais";
      } catch (e) { desenhar(e.message); }
    });
  };
  desenhar();
};
const val = (id) => document.getElementById(id).value;

telas.hoje = async function () {
  const [hoje, prog, missoes] = await Promise.all([
    api("/hoje"), api("/progresso"), api("/missoes"),
  ]);
  const n = Math.min(hoje.pendentes, 30);
  const minutos = Math.max(1, Math.round(n * 1.2));
  const ultimos7 = prog.atividade.slice(-7);
  const falta = prog.xp_para_proximo_nivel - prog.xp_no_nivel;
  tela.innerHTML = `
    <h1>Bom ver você, ${esc(primeiroNome(estado.eu.nome))}</h1>
    <div class="grade hoje-grade">
      <div class="coluna">
        <section class="destaque">
          <div class="rotulo">Sessão de hoje</div>
          ${n > 0 ? `
            <div class="numero-grande">${n}<small>${n === 1 ? "cartão pronto" : "cartões prontos"}</small></div>
            <p>Cerca de ${minutos} ${minutos === 1 ? "minuto" : "minutos"}. Ganhe até ${n * 10} XP.</p>
            <div class="acao-linha">
              <button class="botao amarelo" id="comecar">Começar sessão</button>
              <span class="dica-tecla so-pc">ou pressione Enter</span>
            </div>` : `
            <div class="numero-grande">0<small>cartões para hoje</small></div>
            <p>${hoje.rascunhos > 0
              ? `Você tem ${plural(hoje.rascunhos, "rascunho", "rascunhos")} esperando aprovação.`
              : "Tudo em dia. Envie um material para gerar novos cartões."}</p>
            <div class="acao-linha">
              <a class="botao amarelo" href="#/materiais">${hoje.rascunhos > 0 ? "Revisar rascunhos" : "Ir para Materiais"}</a>
            </div>`}
        </section>
        <section class="cartao">
          <div class="cabeca"><h2>Nível ${prog.nivel}</h2>
            <span class="nota">faltam ${falta} XP para o nível ${prog.nivel + 1}</span></div>
          <div class="barra"><i style="width:${(100 * prog.xp_no_nivel / prog.xp_para_proximo_nivel).toFixed(1)}%"></i></div>
          <p class="nota" style="margin:12px 0 0">Seu nível nunca diminui, mesmo se você faltar um dia.</p>
        </section>
      </div>
      <div class="coluna">
        <section class="cartao">
          <div class="cabeca"><h2>🔥 ${plural(prog.sequencia, "dia seguido", "dias seguidos")}</h2>
            <span class="nota">1 descanso por semana${prog.descanso_disponivel ? "" : " (já usado)"}</span></div>
          <div class="dias">${ultimos7.map((d) => `<i class="${d.xp > 0 ? "feito" : ""}" title="${esc(d.data)}"></i>`).join("")}</div>
        </section>
        <section class="cartao">
          <h2>Missões de hoje <span class="nota">(opcionais)</span></h2>
          ${missoes.map(desenharMissao).join("")}
        </section>
      </div>
    </div>
    ${hoje.rascunhos > 0 && n > 0 ? `<p class="nota" style="margin-top:22px">Há ${plural(hoje.rascunhos, "rascunho", "rascunhos")} esperando aprovação em <a href="#/materiais">Materiais</a>.</p>` : ""}`;
  const botao = document.getElementById("comecar");
  if (botao) botao.addEventListener("click", iniciarSessao);
};

function desenharMissao(m) {
  return `<div class="missao">
    <div class="cabeca"><span>${esc(m.titulo)}</span>
      <span class="selo ${m.concluida ? "ok" : "aberta"}">${m.concluida ? "Concluída" : `${m.progresso}/${m.meta}`}</span></div>
    <div class="barra verde"><i style="width:${(100 * m.progresso / m.meta).toFixed(0)}%"></i></div>
  </div>`;
}

/* ---------- sessão de revisão ---------- */
async function iniciarSessao() {
  const fila = await api("/sessao/iniciar", { metodo: "POST" });
  if (!fila.length) { aviso("Nenhum cartão para revisar agora."); return; }
  estado.sessao = { fila, i: 0, revelado: false, serie: 0, novas: [], ocupado: false };
  location.hash = "#/sessao";
}

telas.sessao = function () {
  const s = estado.sessao;
  if (!s) { location.hash = "#/hoje"; return; }
  const c = s.fila[s.i];
  const tracos = s.fila.map((_, j) =>
    `<i class="${j < s.i ? "feito" : j === s.i ? "atual" : ""}"></i>`).join("");
  const topo = `
    <div class="progresso-sessao">
      <strong>Cartão ${s.i + 1} de ${s.fila.length}</strong>
      <div class="tracos" aria-hidden="true">${tracos}</div>
      ${s.serie >= 2 ? `<span class="serie">${s.serie} acertos seguidos</span>` : ""}
      <button class="link" id="pausar">Pausar</button>
    </div>`;
  if (!s.revelado) {
    tela.innerHTML = `${topo}
      <article class="carta pergunta-so">
        <span class="rotulo roxo">Pergunta</span>
        <div class="texto-pergunta">${esc(c.pergunta)}</div>
      </article>
      <div class="abaixo"><div class="acao-linha">
        <button class="botao roxo" id="mostrar">Mostrar resposta</button>
        <span class="nota so-pc">Espaço</span></div></div>`;
    document.getElementById("mostrar").addEventListener("click", revelar);
  } else {
    tela.innerHTML = `${topo}
      <article class="carta" id="carta">
        <span class="rotulo">Pergunta</span>
        <div class="texto-pergunta" style="font-size:20px">${esc(c.pergunta)}</div>
        <hr>
        <span class="rotulo roxo">Resposta</span>
        <div class="texto-resposta">${esc(c.resposta)}</div>
        <div class="trecho"><span class="rotulo">Trecho de origem · página ${esc(c.trecho.pagina)}</span>${esc(c.trecho.texto)}</div>
      </article>
      <div class="abaixo">
        <p class="nota" style="margin:0">Como foi lembrar?</p>
        <div class="respostas">
          ${[["ERREI", "Errei", 2], ["DIFICIL", "Difícil", 5], ["BOM", "Bom", 8], ["FACIL", "Fácil", 10]]
            .map(([b, nome, xp], k) => `<button class="resp r${k + 1}" data-botao="${b}">${nome}
              <small>+${xp} XP<span class="so-pc"> · tecla ${k + 1}</span></small></button>`).join("")}
        </div>
      </div>`;
    tela.querySelectorAll("[data-botao]").forEach((b) =>
      b.addEventListener("click", () => responder(b.dataset.botao)));
  }
  document.getElementById("pausar").addEventListener("click", () => finalizarSessao(false));
};

function revelar() {
  estado.sessao.revelado = true;
  telas.sessao();
}

async function responder(botao) {
  const s = estado.sessao;
  if (!s || s.ocupado) return;
  s.ocupado = true;
  tela.querySelectorAll(".resp").forEach((b) => { b.disabled = true; });
  try {
    const r = await api(`/cartoes/${s.fila[s.i].id}/responder`, { metodo: "POST", corpo: { botao } });
    s.serie = botao === "BOM" || botao === "FACIL" ? s.serie + 1 : 0;
    s.novas.push(...r.novas_conquistas);
    Object.assign(estado.eu, { xp_total: r.xp_total, nivel: r.nivel, sequencia: r.sequencia });
    desenharMoldura("sessao");
    if (r.xp_ganho > 0 && !estado.eu.modo_foco) {
      document.getElementById("carta")?.insertAdjacentHTML("beforeend", `<div class="xp-pulo">+${r.xp_ganho} XP</div>`);
      await new Promise((ok) => setTimeout(ok, 650));
    }
    if (r.subiu_de_nivel) aviso(`Você chegou ao nível ${r.nivel}!`);
    else if (r.sugerir_pausa) aviso("Bom ritmo! Se quiser, faça uma pausa de 5 minutos.");
    s.i += 1;
    s.revelado = false;
    if (s.i >= s.fila.length) await finalizarSessao(true);
    else telas.sessao();
  } catch (e) {
    aviso(e.message);
    tela.querySelectorAll(".resp").forEach((b) => { b.disabled = false; });
  } finally {
    s.ocupado = false;
  }
}

async function finalizarSessao(encerrar) {
  const s = estado.sessao;
  const resumo = await api(encerrar ? "/sessao/encerrar" : "/sessao/pausar", { metodo: "POST" })
    .catch(() => null);
  estado.resumo = { resumo, novas: s ? s.novas : [], pausada: !encerrar };
  if (encerrar) estado.sessao = null;
  location.hash = "#/resumo";
}

telas.resumo = async function () {
  const dados = estado.resumo;
  if (!dados || !dados.resumo) { location.hash = "#/hoje"; return; }
  const [prog, missoes] = await Promise.all([api("/progresso"), api("/missoes")]);
  await atualizarEu(); desenharMoldura("resumo");
  const r = dados.resumo;
  const falta = prog.xp_para_proximo_nivel - prog.xp_no_nivel;
  const nova = dados.novas[0];
  tela.innerHTML = `
    <section class="destaque resumo-topo">
      <div><h1>${dados.pausada ? "Sessão pausada" : "Sessão concluída"}</h1>
        <p style="margin:0">${plural(r.respondidos, "cartão", "cartões")} em ${plural(Math.max(r.minutos, 1), "minuto", "minutos")}. ${r.acertos} com Bom ou Fácil. Boa, ${esc(primeiroNome(estado.eu.nome))}.</p></div>
      <div class="xp-ganho">+${r.xp_ganho}<small>XP ganhos</small></div>
    </section>
    <div class="grade tres" style="margin-top:22px">
      <section class="cartao" style="align-self:stretch;display:grid;align-content:center">
        <h2>Nível ${prog.nivel} → ${falta <= 30 ? `quase no ${prog.nivel + 1}` : `rumo ao ${prog.nivel + 1}`}</h2>
        <div class="barra amarela"><i style="width:${(100 * prog.xp_no_nivel / prog.xp_para_proximo_nivel).toFixed(1)}%"></i></div>
        <p class="nota" style="margin-top:12px">Faltam ${falta} XP.${falta <= 30 ? " Uma sessão curta resolve." : ""}</p>
      </section>
      <section class="cartao"><h2>Missões</h2><div class="lista" style="gap:12px">
        ${missoes.map((m) => `<div class="missao-caixa ${m.concluida ? "ok" : "aberta"}">${m.concluida ? "Concluída" : "Em aberto"}: ${esc(m.titulo)}${m.concluida ? "" : ` (${m.progresso}/${m.meta})`}</div>`).join("")}
      </div></section>
      <section class="cartao conquista-nova">
        ${nova ? `<span class="rotulo roxo" style="color:var(--roxo-2)">Nova conquista</span>
          <div class="medalha"></div><h2 style="margin:6px 0 0">${esc(nova.titulo)}</h2>
          <p class="nota">${esc(nova.descricao)}</p>
          ${dados.novas.length > 1 ? `<p class="nota">e mais ${dados.novas.length - 1} em Progresso</p>` : ""}`
        : `<span class="rotulo">Conquistas</span><div class="medalha vazia"></div>
          <p class="nota">${prog.conquistas.filter((c) => c.obtida).length} de ${prog.conquistas.length} conquistadas</p>`}
      </section>
    </div>
    <div class="acao-linha" style="margin-top:22px;justify-content:space-between">
      <div class="faixa" style="flex:1">${esc(r.mensagem)}${r.restantes === 0 ? " Seus próximos cartões já estão agendados." : ""}</div>
      ${dados.pausada && estado.sessao
        ? `<button class="botao roxo" id="continuar">Continuar sessão</button><button class="botao claro" id="encerrar">Encerrar</button>`
        : `<a class="botao roxo" href="#/hoje">Voltar ao início</a>`}
    </div>`;
  document.getElementById("continuar")?.addEventListener("click", () => { location.hash = "#/sessao"; });
  document.getElementById("encerrar")?.addEventListener("click", () => finalizarSessao(true));
};

/* ---------- materiais, geração e rascunhos ---------- */
telas.materiais = async function () {
  const [docs, rascunhos] = await Promise.all([
    api("/documentos"), api("/cartoes?status=rascunho"),
  ]);
  const porDoc = {};
  rascunhos.forEach((c) => { porDoc[c.documento_id] = (porDoc[c.documento_id] || 0) + 1; });
  tela.innerHTML = `
    <div class="cabeca"><h1 style="margin:0">Materiais</h1>
      <label class="botao roxo pequeno" for="arquivo">Enviar material</label></div>
    <input type="file" id="arquivo" accept="application/pdf,.pdf" hidden>
    <p class="nota">PDF com texto selecionável, até 20 MB. Os cartões são feitos só a partir do seu material.</p>
    <div class="lista" id="lista-docs" style="margin-top:18px">
      ${docs.length ? docs.map((d) => desenharDoc(d, porDoc[d.id] || 0)).join("") : `
        <div class="cartao vazio"><h2>Nenhum material ainda</h2>
          <p>Envie um PDF de aula para começar.</p></div>`}
    </div>`;
  document.getElementById("arquivo").addEventListener("change", enviarPdf);
  tela.querySelectorAll("[data-gerar]").forEach((b) =>
    b.addEventListener("click", () => abrirGeracao(b.dataset.gerar)));
};

function desenharDoc(d, rascunhos) {
  return `<section class="cartao doc" id="doc-${d.id}">
    <div class="cabeca"><h2>${esc(d.nome_arquivo)}</h2><span class="selo ok">Pronto</span></div>
    <p class="nota">${plural(d.num_paginas, "página", "páginas")} · ${plural(d.num_trechos, "trecho", "trechos")}</p>
    <div class="acoes" id="acoes-${d.id}">
      <button class="botao suave pequeno" data-gerar="${d.id}">Gerar cartões</button>
      ${rascunhos ? `<a class="botao verde pequeno" href="#/rascunhos/${d.id}">Revisar ${plural(rascunhos, "rascunho", "rascunhos")}</a>` : ""}
    </div>
  </section>`;
}

async function enviarPdf(ev) {
  const arquivo = ev.target.files[0];
  if (!arquivo) return;
  const lista = document.getElementById("lista-docs");
  lista.querySelector(".vazio")?.remove();
  lista.insertAdjacentHTML("afterbegin", `<section class="cartao doc" id="enviando">
    <div class="cabeca"><h2>${esc(arquivo.name)}</h2><span class="selo aberta">Processando</span></div>
    <p class="nota">Lendo o PDF e preparando os trechos. Pode levar alguns segundos.</p>
    <div class="barra andando"><i></i></div></section>`);
  const form = new FormData();
  form.append("arquivo", arquivo);
  try {
    const doc = await api("/documentos", { metodo: "POST", corpo: form });
    const aviso_ = doc.paginas_sem_texto.length
      ? ` Páginas sem texto: ${doc.paginas_sem_texto.join(", ")}.` : "";
    aviso(`Material pronto!${aviso_}`);
    await telas.materiais();
  } catch (e) {
    document.getElementById("enviando").outerHTML = `<section class="cartao doc">
      <div class="cabeca"><h2>${esc(arquivo.name)}</h2><span class="selo erro">Erro</span></div>
      <p class="nota">${esc(e.message)} Envie outro arquivo.</p></section>`;
  }
  ev.target.value = "";
}

function abrirGeracao(docId) {
  const acoes = document.getElementById(`acoes-${docId}`);
  acoes.outerHTML = `<form class="acoes" id="gerar-${docId}" style="display:block">
    <div class="linha-campos">
      <label class="campo"><span>Tópico (opcional)</span>
        <input id="topico-${docId}" placeholder="Ex.: interseção de conjuntos" maxlength="200"></label>
      <label class="campo"><span>Quantidade</span>
        <select id="qtd-${docId}">${[3, 5, 8, 10].map((q) => `<option ${q === 5 ? "selected" : ""}>${q}</option>`).join("")}</select></label>
    </div>
    <div class="acoes" style="margin-top:0">
      <button class="botao roxo pequeno">Gerar</button>
      <button type="button" class="botao claro pequeno" id="cancelar-${docId}">Cancelar</button>
    </div></form>`;
  document.getElementById(`cancelar-${docId}`).addEventListener("click", () => telas.materiais());
  document.getElementById(`gerar-${docId}`).addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const topico = document.getElementById(`topico-${docId}`).value.trim();
    const quantidade = Number(document.getElementById(`qtd-${docId}`).value);
    form.innerHTML = `<p class="nota">Gerando cartões a partir do seu material. Com o modelo local, pode levar até 2 minutos.</p>
      <div class="barra andando"><i></i></div>`;
    try {
      const r = await api(`/documentos/${docId}/gerar`, {
        metodo: "POST", corpo: { topico: topico || null, quantidade },
      });
      const desc = r.descartados ? ` ${plural(r.descartados, "foi descartado", "foram descartados")} por não seguir o material.` : "";
      aviso(`${plural(r.rascunhos.length, "rascunho criado", "rascunhos criados")}.${desc}`);
      location.hash = r.rascunhos.length ? `#/rascunhos/${docId}` : "#/materiais";
      if (!r.rascunhos.length) telas.materiais();
    } catch (e) {
      form.innerHTML = `<p class="erro-texto">${esc(e.message)}</p>
        <button type="button" class="botao claro pequeno" id="voltar-${docId}">Voltar</button>`;
      document.getElementById(`voltar-${docId}`).addEventListener("click", () => telas.materiais());
    }
  });
}

telas.rascunhos = async function (docId) {
  const filtro = docId ? `&documento_id=${encodeURIComponent(docId)}` : "";
  const lista = await api(`/cartoes?status=rascunho${filtro}`);
  let i = 0, editando = false, confirmarExclusao = false;
  const desenhar = () => {
    if (i >= lista.length) {
      tela.innerHTML = `<h1>Revisar cartões</h1><div class="cartao vazio">
        <h2>Nenhum rascunho para revisar</h2><p>Os cartões aprovados já entram na sua sessão de hoje.</p>
        <div class="acoes" style="justify-content:center">
          <a class="botao roxo" href="#/hoje">Ir para Hoje</a><a class="botao claro" href="#/materiais">Materiais</a></div></div>`;
      return;
    }
    const c = lista[i];
    tela.innerHTML = `
      <div class="cabeca"><h1 style="margin:0">Revisar cartões</h1><span class="nota">${i + 1} de ${lista.length}</span></div>
      <article class="carta" style="margin-top:14px">
        ${editando ? `
          <label class="campo"><span>Pergunta</span><textarea id="ed-pergunta" maxlength="500">${esc(c.pergunta)}</textarea></label>
          <label class="campo"><span>Resposta</span><textarea id="ed-resposta" maxlength="1000">${esc(c.resposta)}</textarea></label>` : `
          <span class="rotulo">Pergunta</span><div class="texto-pergunta" style="font-size:20px">${esc(c.pergunta)}</div>
          <hr><span class="rotulo roxo">Resposta</span><div class="texto-resposta">${esc(c.resposta)}</div>`}
        <div class="trecho"><span class="rotulo">Trecho de origem · página ${esc(c.trecho.pagina)}</span>${esc(c.trecho.texto)}</div>
      </article>
      <div class="abaixo" style="max-width:640px;margin-inline:auto">
        ${editando ? `
          <button class="botao verde cheio" id="salvar">Salvar e aprovar</button>
          <button class="botao claro cheio" id="cancelar">Cancelar edição</button>` : confirmarExclusao ? `
          <p class="erro-texto" style="margin:0">Excluir este cartão? Não dá para desfazer.</p>
          <div class="grade" style="grid-template-columns:1fr 1fr;width:100%">
            <button class="botao perigo" id="sim-excluir">Excluir</button>
            <button class="botao claro" id="nao-excluir">Manter</button></div>` : `
          <button class="botao verde cheio" id="aprovar">Aprovar</button>
          <div class="grade" style="grid-template-columns:1fr 1fr;width:100%">
            <button class="botao claro" id="editar">Editar</button>
            <button class="botao claro" id="excluir">Excluir</button></div>`}
      </div>`;
    const ligar = (id, fn) => document.getElementById(id)?.addEventListener("click", fn);
    const proximo = () => { i += 1; editando = false; confirmarExclusao = false; desenhar(); };
    ligar("aprovar", async () => {
      try { await api(`/cartoes/${c.id}/aprovar`, { metodo: "POST" }); proximo(); } catch (e) { aviso(e.message); }
    });
    ligar("editar", () => { editando = true; desenhar(); });
    ligar("cancelar", () => { editando = false; desenhar(); });
    ligar("salvar", async () => {
      try {
        await api(`/cartoes/${c.id}`, { metodo: "PATCH", corpo: { pergunta: val("ed-pergunta"), resposta: val("ed-resposta") } });
        await api(`/cartoes/${c.id}/aprovar`, { metodo: "POST" });
        proximo();
      } catch (e) { aviso(e.message); }
    });
    ligar("excluir", () => { confirmarExclusao = true; desenhar(); });
    ligar("nao-excluir", () => { confirmarExclusao = false; desenhar(); });
    ligar("sim-excluir", async () => {
      try { await api(`/cartoes/${c.id}`, { metodo: "DELETE" }); proximo(); } catch (e) { aviso(e.message); }
    });
  };
  desenhar();
};

/* ---------- progresso ---------- */
telas.progresso = async function () {
  const p = await api("/progresso");
  const maxXp = Math.max(...p.atividade.map((d) => d.xp), 1);
  const nivelCor = (xp) => (xp === 0 ? "" : xp >= maxXp * 0.66 ? "n3" : xp >= maxXp * 0.33 ? "n2" : "n1");
  const obtidas = p.conquistas.filter((c) => c.obtida).length;
  tela.innerHTML = `
    <h1>Progresso</h1>
    <div class="grade tres">
      <section class="cartao"><span class="rotulo">Nível</span><div class="numero-medio">${p.nivel}</div>
        <div class="barra" style="margin:8px 0"><i style="width:${(100 * p.xp_no_nivel / p.xp_para_proximo_nivel).toFixed(1)}%"></i></div>
        <span class="nota">${p.xp_no_nivel} / ${p.xp_para_proximo_nivel} XP</span></section>
      <section class="cartao"><span class="rotulo">Sequência</span>
        <div class="numero-medio laranja">${plural(p.sequencia, "dia", "dias")}</div>
        <span class="nota">Descanso desta semana: ${p.descanso_disponivel ? "disponível" : "já usado"}</span></section>
      <section class="cartao"><span class="rotulo">Cartões dominados</span>
        <div class="numero-medio verde-t">${p.cartoes_dominados}</div>
        <span class="nota">de ${plural(p.cartoes_aprovados, "cartão ativo", "cartões ativos")} · ${plural(p.revisoes, "revisão", "revisões")} no total</span></section>
    </div>
    <div class="grade duas" style="margin-top:22px">
      <section class="cartao"><h2>Últimas 4 semanas</h2>
        <div class="mapa">${p.atividade.map((d) => `<i class="${nivelCor(d.xp)}" title="${esc(d.data)}: ${d.xp} XP"></i>`).join("")}</div>
        <p class="nota">Quanto mais escura, mais XP no dia. Dias vazios não tiram nada de você.</p></section>
      <section class="cartao"><h2>Conquistas <span class="nota">${obtidas} de ${p.conquistas.length}</span></h2>
        <div class="medalhas">${p.conquistas.map((c) => `<div class="${c.obtida ? "" : "nao"}" title="${esc(c.descricao)}">
          <div class="medalha ${c.obtida ? "" : "vazia"}"></div><b>${esc(c.titulo)}</b></div>`).join("")}</div></section>
    </div>
    <p class="nota" style="margin-top:16px">Dominado: cartão aprovado que só volta daqui a 21 dias ou mais.</p>`;
};

/* ---------- ajustes: modo foco, sair e excluir conta ---------- */
telas.ajustes = async function () {
  const eu = estado.eu;
  tela.innerHTML = `
    <h1>Ajustes</h1>
    <div class="lista" style="max-width:720px">
      <section class="cartao">
        <div class="cabeca"><h2>Modo foco</h2>
          <button class="botao ${eu.modo_foco ? "verde" : "claro"} pequeno" id="foco-ajustes">${eu.modo_foco ? "Ligado" : "Desligado"}</button></div>
        <p class="nota">Desliga animações e efeitos durante o estudo. Seu XP e sua agenda continuam iguais.</p>
      </section>
      <section class="cartao">
        <h2>Conta</h2>
        <p class="nota">${esc(eu.nome)} · ${esc(eu.email)}</p>
        <button class="botao claro pequeno" id="sair">Sair</button>
      </section>
      <section class="cartao" id="zona-exclusao">
        <h2>Excluir conta</h2>
        <p class="nota">Apaga sua conta e todos os seus dados. Não dá para desfazer.</p>
        <button class="botao perigo pequeno" id="quero-excluir">Excluir minha conta</button>
      </section>
    </div>`;
  document.getElementById("foco-ajustes").addEventListener("click", alternarFoco);
  document.getElementById("sair").addEventListener("click", async () => {
    await api("/logout", { metodo: "POST" }).catch(() => null);
    estado.eu = null; location.hash = "#/entrar";
  });
  document.getElementById("quero-excluir").addEventListener("click", mostrarExclusao);
};

async function mostrarExclusao() {
  const r = await api("/eu/exclusao");
  const zona = document.getElementById("zona-exclusao");
  zona.innerHTML = `
    <h2>Tem certeza?</h2>
    <p>Será apagado para sempre:</p>
    <ul class="nota">
      <li>${plural(r.documentos, "material", "materiais")} e seus índices de busca</li>
      <li>${plural(r.cartoes, "cartão", "cartões")} e ${plural(r.revisoes, "revisão", "revisões")}</li>
      <li>${r.xp_total} XP e ${plural(r.conquistas, "conquista", "conquistas")}</li>
    </ul>
    <form id="form-excluir">
      <label class="campo"><span>Digite sua senha para confirmar</span>
        <input type="password" id="senha-excluir" autocomplete="current-password" required></label>
      <p class="erro-texto" id="erro-excluir"></p>
      <div class="acoes"><button class="botao perigo pequeno">Excluir tudo</button>
        <button type="button" class="botao claro pequeno" id="desistir">Cancelar</button></div>
    </form>`;
  document.getElementById("desistir").addEventListener("click", () => telas.ajustes());
  document.getElementById("form-excluir").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      await api("/eu/excluir", { metodo: "POST", corpo: { senha: val("senha-excluir") } });
      estado.eu = null;
      aviso("Sua conta e seus dados foram apagados.");
      location.hash = "#/entrar";
    } catch (e) { document.getElementById("erro-excluir").textContent = e.message; }
  });
}

/* ---------- atalhos de teclado (sessão e tela Hoje) ---------- */
document.addEventListener("keydown", (ev) => {
  if (ev.target.closest("input, textarea, select") || ev.metaKey || ev.ctrlKey || ev.altKey) return;
  const rota = location.hash.replace(/^#\//, "").split("/")[0] || "hoje";
  if (rota === "hoje" && ev.key === "Enter" && document.getElementById("comecar")) {
    ev.preventDefault(); iniciarSessao();
  }
  if (rota !== "sessao" || !estado.sessao) return;
  if (!estado.sessao.revelado && (ev.key === " " || ev.key === "Enter")) {
    ev.preventDefault(); revelar();
  } else if (estado.sessao.revelado && ["1", "2", "3", "4"].includes(ev.key)) {
    ev.preventDefault(); responder(["ERREI", "DIFICIL", "BOM", "FACIL"][Number(ev.key) - 1]);
  }
});

rotear();
