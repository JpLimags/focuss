/* Focuss: front-end em JS puro. Cada tela chama a API (/api/...) e desenha o HTML.
   Rotas por hash: #/inicio (landing, em inicio.js), #/entrar, #/redefinir/<token>, #/hoje, #/trilha, #/itens/<etapa>,
   #/etapa, #/resultado, #/materiais, #/rascunhos/<doc>, #/sessao, #/resumo,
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

/* Cada troca de tela ganha um número. Uma leitura (GET) que volta depois de o aluno já ter
   mudado de tela é descartada: sem isso, a tela antiga terminava de carregar e cobria a nova. */
const navegacao = { vez: 0 };
const OBSOLETA = "tela-obsoleta";

async function api(caminho, opcoes = {}) {
  const init = { method: opcoes.metodo || "GET", headers: {}, credentials: "same-origin" };
  if (opcoes.corpo instanceof FormData) init.body = opcoes.corpo;
  else if (opcoes.corpo !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opcoes.corpo);
  }
  const vez = navegacao.vez;
  const r = await fetch("/api" + caminho, init);
  if (init.method === "GET" && vez !== navegacao.vez && !opcoes.semRedirecionar) {
    throw Object.assign(new Error(""), { status: OBSOLETA });
  }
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
  ["hoje", "Hoje"], ["trilha", "Trilha"], ["materiais", "Materiais"], ["progresso", "Progresso"],
  ["ajustes", "Ajustes"],
];

function desenharMoldura(rotaAtual) {
  const logado = Boolean(estado.eu) && rotaAtual !== "inicio";
  document.getElementById("app").classList.toggle("sem-menu", !logado);
  ["lateral", "topo", "menu-inferior"].forEach((id) => {
    document.getElementById(id).hidden = !logado;
  });
  if (!logado) return;
  const grupo = {
    rascunhos: "materiais", sessao: "hoje", resumo: "hoje",
    itens: "trilha", etapa: "trilha", resultado: "trilha",
  }[rotaAtual] || rotaAtual;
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
const ROTAS_PUBLICAS = ["inicio", "entrar", "redefinir"];
async function rotear() {
  const vez = ++navegacao.vez;
  const [rota, parametro] = (location.hash.replace(/^#\//, "") || "hoje").split("/");
  if (!estado.eu && !ROTAS_PUBLICAS.includes(rota)) {
    await atualizarEu();
    if (vez !== navegacao.vez) return;
    // Endereço puro, sem tela pedida: quem não entrou vê a página inicial.
    if (!estado.eu) { location.replace(location.hash ? "#/entrar" : "#/inicio"); return; }
  }
  document.body.classList.toggle("na-inicio", rota === "inicio");
  if (vez > 1) scrollTo(0, 0);
  desenharMoldura(rota);
  const tela_ = telas[rota] || telas.hoje;
  try {
    await tela_(parametro);
  } catch (e) {
    if (e.status === OBSOLETA) return;
    if (e.status !== 401) tela.innerHTML = `<div class="cartao vazio"><p class="erro-texto">${esc(e.message)}</p></div>`;
  }
  tela.focus({ preventScroll: true });
}
window.addEventListener("hashchange", rotear);

/* ---------- telas ---------- */
const telas = {};

/* ---------- Miolo: o mascote (um cerebrozinho) ----------
   humor: "feliz" (flutua e pisca), "comemorando" (pula com brilhos), "confuso" (inclina,
   com "?"), "dormindo" (olhos fechados, "z"). No modo foco e com "reduzir movimento" do
   sistema ele fica parado (regras em estilo.css). */
const HUMOR_MIOLO = {
  feliz: "feliz", comemorando: "comemorando", confuso: "pensando", dormindo: "dormindo",
};
function miolo(humor = "feliz", tamanho = 96) {
  return `<svg class="miolo ${humor}" viewBox="0 0 120 120" width="${tamanho}" height="${tamanho}"
    role="img" aria-label="Miolo, o mascote, ${HUMOR_MIOLO[humor] || "feliz"}">
    <g class="miolo-corpo">
      <ellipse cx="45" cy="106" rx="11" ry="5.5" fill="#5b3df5"/>
      <ellipse cx="75" cy="106" rx="11" ry="5.5" fill="#5b3df5"/>
      <path d="M60 12c13 0 21 5 25 11 11 0 21 8 21 20 6 6 9 14 6 23-2 16-16 36-52 36S10 82 8 66c-3-9 0-17 6-23 0-12 10-20 21-20 4-6 12-11 25-11z"
        fill="#9b7bff" stroke="#7a55f0" stroke-width="2.5"/>
      <g fill="none" stroke="#d9ccff" stroke-width="3" stroke-linecap="round">
        <path d="M60 16c-4 8 4 14 0 24"/>
        <path d="M33 29c7 1 9 8 4 12"/>
        <path d="M87 29c-7 1-9 8-4 12"/>
        <path d="M18 50c7-3 13 1 13 8"/>
        <path d="M102 50c-7-3-13 1-13 8"/>
      </g>
      <g class="olhos-abertos">
        <ellipse cx="46" cy="64" rx="9.5" ry="11" fill="#fff"/>
        <ellipse cx="74" cy="64" rx="9.5" ry="11" fill="#fff"/>
        <g class="pupilas" fill="#1b1a3a">
          <circle cx="47.5" cy="66" r="5.5"/><circle cx="75.5" cy="66" r="5.5"/>
        </g>
        <circle cx="50" cy="62.5" r="2" fill="#fff"/><circle cx="78" cy="62.5" r="2" fill="#fff"/>
      </g>
      <g class="olhos-fechados" fill="none" stroke="#1b1a3a" stroke-width="3" stroke-linecap="round">
        <path d="M38 66q8 6 16 0"/><path d="M66 66q8 6 16 0"/>
      </g>
      <circle cx="33" cy="79" r="5.5" fill="#ff8fb1" opacity=".55"/>
      <circle cx="87" cy="79" r="5.5" fill="#ff8fb1" opacity=".55"/>
      <path class="boca boca-feliz" d="M52 81q8 8 16 0" fill="none" stroke="#1b1a3a" stroke-width="3" stroke-linecap="round"/>
      <path class="boca boca-aberta" d="M49 79q11 16 22 0z" fill="#1b1a3a"/>
      <path class="boca boca-confusa" d="M50 85q5-4 10 0t10 0" fill="none" stroke="#1b1a3a" stroke-width="3" stroke-linecap="round"/>
      <ellipse class="boca boca-sono" cx="60" cy="84" rx="3.5" ry="3" fill="#1b1a3a"/>
    </g>
    <g class="extra brilhos" fill="#ffc23d">
      <path d="M14 22l3 7 7 3-7 3-3 7-3-7-7-3 7-3z"/>
      <path d="M104 14l2.5 5.5 5.5 2.5-5.5 2.5-2.5 5.5-2.5-5.5-5.5-2.5 5.5-2.5z"/>
      <path d="M108 70l2 4 4 2-4 2-2 4-2-4-4-2 4-2z"/>
    </g>
    <text class="extra interrogacao" x="98" y="30" font-size="26" font-weight="800" fill="#8b5cf6">?</text>
    <g class="extra zzz" font-weight="800" fill="#8b8aa8">
      <text x="90" y="34" font-size="13">z</text><text x="100" y="20" font-size="18">z</text>
    </g>
  </svg>`;
}

/** Miolo com um balão de fala ao lado. */
function mioloFala(humor, texto, tamanho = 84) {
  return `<div class="miolo-fala">${miolo(humor, tamanho)}<p class="balao">${texto}</p></div>`;
}

telas.inicio = () => desenharInicio(tela);

telas.entrar = function (parametro) {
  estado.eu = null;
  desenharMoldura("entrar");
  let modo = parametro === "cadastro" ? "cadastro" : "entrar";  // "entrar", "cadastro" ou "esqueci"
  const desenhar = (erro = "", ok = "") => {
    if (modo === "esqueci") {
      tela.innerHTML = `
        <div class="entrar"><form class="cartao" id="form-esqueci">
          <div class="marca-miolo">${miolo("confuso", 64)}<div class="marca">Focu<span>ss</span></div></div>
          <h2 style="margin-top:18px">Esqueci minha senha</h2>
          <p class="nota">Informe o e-mail da sua conta. Enviaremos um link para você criar uma senha nova.</p>
          <label class="campo"><span>E-mail</span><input id="email" type="email" autocomplete="email" required></label>
          <p class="erro-texto">${esc(erro)}</p>
          ${ok ? `<p class="faixa">${esc(ok)}</p>` : ""}
          <button class="botao roxo cheio">Enviar link</button>
          <p style="text-align:center;margin:16px 0 0"><button type="button" class="link" id="voltar-entrar">Voltar para o login</button></p>
        </form></div>`;
      document.getElementById("voltar-entrar").addEventListener("click", () => { modo = "entrar"; desenhar(); });
      tela.querySelector("form").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const botao = ev.target.querySelector(".botao");
        botao.disabled = true;
        try {
          const r = await api("/senha/esqueci", { metodo: "POST", corpo: { email: val("email") }, semRedirecionar: true });
          desenhar("", r.mensagem);
        } catch (e) { desenhar(e.message); }
      });
      return;
    }
    tela.innerHTML = `
      <div class="entrar"><form class="cartao" id="form-entrar">
        <div class="marca-miolo">${miolo("feliz", 64)}<a class="marca" href="#/inicio">Focu<span>ss</span></a></div>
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
        ${ok ? `<p class="faixa">${esc(ok)}</p>` : ""}
        <button class="botao roxo cheio">${modo === "entrar" ? "Entrar" : "Criar conta"}</button>
        ${modo === "entrar" ? `<p style="text-align:center;margin:16px 0 0"><button type="button" class="link" id="esqueci">Esqueci minha senha</button></p>` : ""}
      </form></div>`;
    tela.querySelectorAll("[data-modo]").forEach((b) => b.addEventListener("click", () => {
      modo = b.dataset.modo; desenhar();
    }));
    document.getElementById("esqueci")?.addEventListener("click", () => { modo = "esqueci"; desenhar(); });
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
  desenhar("", estado.avisoEntrar || "");
  estado.avisoEntrar = null;
};

telas.redefinir = function (token) {
  estado.eu = null;
  desenharMoldura("redefinir");
  const desenhar = (erro = "") => {
    tela.innerHTML = `
      <div class="entrar"><form class="cartao" id="form-redefinir">
        <div class="marca">Focu<span>ss</span></div>
        <h2 style="margin-top:18px">Criar senha nova</h2>
        <label class="campo"><span>Senha nova</span><input id="senha" type="password" minlength="8" autocomplete="new-password" required></label>
        <label class="campo"><span>Repita a senha</span><input id="senha2" type="password" minlength="8" autocomplete="new-password" required></label>
        <p class="nota">Pelo menos 8 caracteres.</p>
        <p class="erro-texto">${esc(erro)}</p>
        <button class="botao roxo cheio">Salvar senha</button>
        <p style="text-align:center;margin:16px 0 0"><a class="link" href="#/entrar">Voltar para o login</a></p>
      </form></div>`;
    tela.querySelector("form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      if (val("senha") !== val("senha2")) { desenhar("As duas senhas não são iguais."); return; }
      try {
        await api("/senha/redefinir", { metodo: "POST", corpo: { token: token || "", senha: val("senha") }, semRedirecionar: true });
        estado.avisoEntrar = "Senha alterada. Entre com a senha nova.";
        location.hash = "#/entrar";
      } catch (e) { desenhar(e.message); }
    });
  };
  desenhar();
};
const val = (id) => document.getElementById(id).value;

telas.hoje = async function () {
  const [hoje, prog, missoes, trilhas] = await Promise.all([
    api("/hoje"), api("/progresso"), api("/missoes"), api("/trilha"),
  ]);
  const proxima = proximaEtapa(trilhas);
  const n = Math.min(hoje.pendentes, 30);
  const minutos = Math.max(1, Math.round(n * 1.2));
  const ultimos7 = prog.atividade.slice(-7);
  const falta = prog.xp_para_proximo_nivel - prog.xp_no_nivel;
  const [humor, recado] = n > 0
    ? ["feliz", `Bora? ${plural(n, "cartão te espera", "cartões te esperam")}. Uns ${minutos} min e pronto.`]
    : proxima
      ? ["feliz", "Fila de cartões zerada! Que tal uma etapa da trilha?"]
      : ["dormindo", "Tudo em dia. Vou tirar um cochilo até a próxima revisão."];
  tela.innerHTML = `
    <h1>Bom ver você, ${esc(primeiroNome(estado.eu.nome))}</h1>
    ${mioloFala(humor, esc(recado))}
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
          <div class="cabeca"><h2>Trilha de conhecimento</h2>
            ${proxima ? `<span class="nota">${esc(proxima.trilha.nome_arquivo)}</span>` : ""}</div>
          ${proxima
            ? `<p style="margin:0 0 14px">Próxima: <b>${esc(proxima.etapa.titulo)}</b></p>
               <a class="botao suave pequeno" href="#/trilha">Continuar a trilha</a>`
            : `<p class="nota">${trilhas.some((t) => t.etapas.length)
                ? "Todas as etapas liberadas foram concluídas."
                : "Responda exercícios de verdade sobre o seu material, etapa por etapa."}</p>
               <a class="botao suave pequeno" href="#/trilha">Abrir a trilha</a>`}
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
      ${miolo(dados.pausada ? "dormindo" : "comemorando", 88)}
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
      <a class="botao claro pequeno" href="#/trilha">Trilha</a>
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

/* ---------- trilha de conhecimento ---------- */
const NOME_TIPO = { multipla: "Múltipla escolha", vf: "Verdadeiro ou falso", lacuna: "Complete a lacuna" };
const MINIMO_ITENS = 3;

function proximaEtapa(trilhas) {
  for (const t of trilhas) {
    const e = t.etapas.find((x) => x.liberada && !x.concluida);
    if (e) return { trilha: t, etapa: e };
  }
  return null;
}

telas.trilha = async function () {
  const trilhas = await api("/trilha");
  tela.innerHTML = `
    <h1>Trilha de conhecimento</h1>
    <p class="nota">Cada material vira uma trilha de etapas, na ordem do conteúdo. Responda os itens de cada etapa:
      acertando 70%, a próxima abre. Cada etapa dá XP na primeira vez que você conclui.</p>
    <div class="lista" style="margin-top:18px">
      ${trilhas.length ? trilhas.map(desenharTrilha).join("") : `
        <div class="cartao vazio"><h2>Nenhum material ainda</h2>
          <p>Envie um PDF em Materiais para montar sua primeira trilha.</p>
          <a class="botao roxo" href="#/materiais">Ir para Materiais</a></div>`}
    </div>`;
  tela.querySelectorAll("[data-montar]").forEach((b) => b.addEventListener("click", async () => {
    b.disabled = true;
    try { await api(`/documentos/${b.dataset.montar}/trilha`, { metodo: "POST" }); await telas.trilha(); }
    catch (e) { aviso(e.message); b.disabled = false; }
  }));
  tela.querySelectorAll("[data-gerar-itens]").forEach((b) =>
    b.addEventListener("click", () => gerarItens(b.dataset.gerarItens, b.closest(".etapa-acoes"))));
  tela.querySelectorAll("[data-comecar]").forEach((b) =>
    b.addEventListener("click", () => comecarEtapa(b.dataset.comecar)));
};

function desenharTrilha(t) {
  if (!t.etapas.length) {
    return `<section class="cartao doc">
      <div class="cabeca"><h2>${esc(t.nome_arquivo)}</h2><span class="selo aberta">Sem trilha</span></div>
      <p class="nota">Divida este material em etapas para estudar em sequência.</p>
      <div class="acoes"><button class="botao roxo pequeno" data-montar="${t.documento_id}">Montar trilha</button></div>
    </section>`;
  }
  const feitas = t.etapas.filter((e) => e.concluida).length;
  return `<section class="cartao doc">
    <div class="cabeca"><h2>${esc(t.nome_arquivo)}</h2>
      <span class="selo ${feitas === t.etapas.length ? "ok" : "roxo"}">${feitas} de ${t.etapas.length} etapas</span></div>
    <div class="barra verde" style="margin-bottom:18px"><i style="width:${(100 * feitas / t.etapas.length).toFixed(0)}%"></i></div>
    <ol class="trilha">${t.etapas.map(desenharEtapa).join("")}</ol>
  </section>`;
}

function desenharEtapa(e) {
  const estadoEtapa = e.concluida ? "feita" : e.liberada ? "aberta" : "fechada";
  const marca = e.concluida ? "✓" : e.liberada ? e.ordem + 1 : "🔒";
  const melhor = e.melhor_total ? `Melhor resultado: ${e.melhor_acertos} de ${e.melhor_total}` : "";
  const pronta = e.itens_aprovados >= MINIMO_ITENS;
  let info, acoes = "";
  if (!e.liberada) info = "Conclua a etapa anterior para liberar.";
  else if (pronta) info = `${plural(e.itens_aprovados, "item", "itens")}${melhor ? ` · ${melhor}` : ""}`;
  else if (e.rascunhos) info = `${plural(e.rascunhos, "item gerado", "itens gerados")} esperando sua aprovação.`;
  else info = "Gere os itens desta etapa para começar.";
  if (e.liberada && pronta) {
    acoes += `<button class="botao ${e.concluida ? "claro" : "amarelo"} pequeno" data-comecar="${e.id}">${e.concluida ? "Refazer" : "Começar"}</button>`;
  }
  if (e.rascunhos) acoes += `<a class="botao verde pequeno" href="#/itens/${e.id}">Revisar ${plural(e.rascunhos, "item", "itens")}</a>`;
  if (!e.rascunhos && (e.liberada || pronta)) {
    acoes += `<button class="botao suave pequeno" data-gerar-itens="${e.id}">${pronta ? "Gerar mais itens" : "Gerar itens"}</button>`;
  }
  return `<li class="etapa ${estadoEtapa}">
    <span class="etapa-marca" aria-hidden="true">${marca}</span>
    <div class="etapa-corpo">
      <strong>${esc(e.titulo)}</strong>
      <span class="nota">${esc(info)}</span>
      ${acoes ? `<div class="acoes etapa-acoes">${acoes}</div>` : ""}
    </div>
  </li>`;
}

async function gerarItens(etapaId, caixa) {
  caixa.innerHTML = `<div style="width:100%"><p class="nota" style="margin:0 0 8px">Criando itens a partir do seu material. Com o modelo local, pode levar até 2 minutos.</p>
    <div class="barra andando"><i></i></div></div>`;
  try {
    const r = await api(`/etapas/${etapaId}/gerar`, { metodo: "POST", corpo: { quantidade: 6 } });
    const desc = r.descartados ? ` ${plural(r.descartados, "foi descartado", "foram descartados")} por não seguir o material.` : "";
    aviso(`${plural(r.rascunhos.length, "item criado", "itens criados")}.${desc}`);
    if (r.rascunhos.length) location.hash = `#/itens/${etapaId}`;
    else await telas.trilha();
  } catch (e) {
    caixa.innerHTML = `<p class="erro-texto" style="margin:0">${esc(e.message)}</p>
      <button class="botao claro pequeno" id="voltar-trilha">Voltar</button>`;
    document.getElementById("voltar-trilha").addEventListener("click", () => telas.trilha());
  }
}

function enunciadoHtml(item) {
  // A lacuna aparece como um espaço destacado no meio da frase.
  return esc(item.enunciado).replace("___", '<span class="lacuna" aria-label="lacuna">&nbsp;</span>');
}

telas.itens = async function (etapaId) {
  const itens = await api(`/etapas/${etapaId}/itens`);
  const rascunhos = itens.filter((i) => !i.aprovado);
  const aprovados = itens.length - rascunhos.length;
  tela.innerHTML = `
    <div class="cabeca"><h1 style="margin:0">Revisar itens</h1>
      <a class="link" href="#/trilha">Voltar para a trilha</a></div>
    <p class="nota">Confira se cada item está certo. Só os aprovados entram na etapa. ${plural(aprovados, "item já aprovado", "itens já aprovados")}.</p>
    ${rascunhos.length ? `<div class="acoes" style="margin:0 0 18px">
        <button class="botao verde" id="aprovar-todos">Aprovar todos (${rascunhos.length})</button></div>` : ""}
    <div class="lista">
      ${rascunhos.length ? rascunhos.map(desenharItemRevisao).join("") : `
        <div class="cartao vazio"><h2>Nenhum item para revisar</h2>
          <p>${aprovados >= MINIMO_ITENS ? "Tudo pronto para fazer a etapa." : `Aprove pelo menos ${MINIMO_ITENS} itens para fazer a etapa.`}</p>
          <div class="acoes" style="justify-content:center">
            ${aprovados >= MINIMO_ITENS ? `<button class="botao amarelo" id="comecar-etapa">Começar etapa</button>` : ""}
            <a class="botao claro" href="#/trilha">Voltar para a trilha</a></div></div>`}
    </div>`;
  document.getElementById("aprovar-todos")?.addEventListener("click", async () => {
    try { await api(`/etapas/${etapaId}/aprovar-todos`, { metodo: "POST" }); await telas.itens(etapaId); }
    catch (e) { aviso(e.message); }
  });
  document.getElementById("comecar-etapa")?.addEventListener("click", () => comecarEtapa(etapaId));
  tela.querySelectorAll("[data-aprovar-item]").forEach((b) => b.addEventListener("click", async () => {
    try { await api(`/itens/${b.dataset.aprovarItem}/aprovar`, { metodo: "POST" }); await telas.itens(etapaId); }
    catch (e) { aviso(e.message); }
  }));
  tela.querySelectorAll("[data-excluir-item]").forEach((b) => b.addEventListener("click", async () => {
    try { await api(`/itens/${b.dataset.excluirItem}`, { metodo: "DELETE" }); await telas.itens(etapaId); }
    catch (e) { aviso(e.message); }
  }));
};

function desenharItemRevisao(i) {
  let resposta;
  if (i.tipo === "multipla") {
    resposta = `<ol class="alternativas-lista">${i.alternativas.map((a, k) =>
      `<li class="${String(k) === i.gabarito ? "certa" : ""}">${esc(a)}${String(k) === i.gabarito ? " <b>(correta)</b>" : ""}</li>`).join("")}</ol>`;
  } else {
    resposta = `<p style="margin:10px 0 0"><span class="rotulo roxo">Resposta</span> <b>${esc(i.gabarito_texto)}</b></p>`;
  }
  return `<article class="cartao item-revisao">
    <span class="selo roxo">${NOME_TIPO[i.tipo]}</span>
    <div class="texto-item">${enunciadoHtml(i)}</div>
    ${resposta}
    <div class="trecho"><span class="rotulo">Trecho de origem · página ${esc(i.trecho.pagina)}</span>${esc(i.trecho.texto)}</div>
    <div class="acoes">
      <button class="botao verde pequeno" data-aprovar-item="${i.id}">Aprovar</button>
      <button class="botao claro pequeno" data-excluir-item="${i.id}">Excluir</button>
    </div>
  </article>`;
}

async function comecarEtapa(etapaId) {
  try {
    const inicio = await api(`/etapas/${etapaId}/iniciar`, { metodo: "POST" });
    estado.etapa = { ...inicio, i: 0, correcao: null, escolha: null, acertos: 0, ocupado: false, novas: [] };
    location.hash = "#/etapa";
  } catch (e) { aviso(e.message); }
}

telas.etapa = function () {
  const s = estado.etapa;
  if (!s) { location.hash = "#/trilha"; return; }
  const item = s.itens[s.i];
  const c = s.correcao;
  const tracos = s.itens.map((_, j) =>
    `<i class="${j < s.i || (j === s.i && c) ? "feito" : j === s.i ? "atual" : ""}"></i>`).join("");
  let corpo;
  if (item.tipo === "multipla") {
    corpo = `<div class="alternativas">${item.alternativas.map((a, k) => {
      let classe = "";
      if (c) classe = String(k) === c.gabarito ? "certa" : String(k) === s.escolha ? "errada" : "apagada";
      return `<button class="alternativa ${classe}" data-resposta="${k}" ${c ? "disabled" : ""}>
        <span class="letra">${"ABCD"[k]}</span><span>${esc(a)}</span></button>`;
    }).join("")}</div>`;
  } else if (item.tipo === "vf") {
    corpo = `<div class="alternativas vf">${[["V", "Verdadeiro"], ["F", "Falso"]].map(([v, nome]) => {
      let classe = "";
      if (c) classe = v === c.gabarito ? "certa" : v === s.escolha ? "errada" : "apagada";
      return `<button class="alternativa ${classe}" data-resposta="${v}" ${c ? "disabled" : ""}>
        <span class="letra">${v}</span><span>${nome}</span></button>`;
    }).join("")}</div>`;
  } else {
    corpo = `<form id="form-lacuna" class="lacuna-form">
      <label class="campo"><span>Sua resposta</span>
        <input id="resposta-lacuna" autocomplete="off" maxlength="200" ${c ? "disabled" : ""} value="${esc(s.escolha || "")}"
          class="${c ? (c.correta ? "certa" : "errada") : ""}"></label>
      ${c ? "" : `<button class="botao roxo">Confirmar</button>`}
    </form>`;
  }
  tela.innerHTML = `
    <div class="progresso-sessao">
      <strong>${esc(s.titulo)} · item ${s.i + 1} de ${s.itens.length}</strong>
      <div class="tracos" aria-hidden="true">${tracos}</div>
      <span class="serie">${s.acertos} ${s.acertos === 1 ? "acerto" : "acertos"} · precisa de ${s.acertos_para_passar}</span>
      <button class="link" id="sair-etapa">Sair</button>
    </div>
    <article class="carta" id="carta">
      <span class="rotulo roxo">${NOME_TIPO[item.tipo]}</span>
      <div class="texto-pergunta">${enunciadoHtml(item)}</div>
      ${corpo}
      ${c ? `<div class="correcao ${c.correta ? "ok" : "erro"}" role="status">
          ${miolo(c.correta ? "comemorando" : "confuso", 52)}
          <div><strong>${c.correta ? "Certo!" : "Não foi dessa vez."}</strong>
          ${c.correta ? "" : `<span>Resposta certa: <b>${esc(c.gabarito_texto)}</b></span>`}</div>
        </div>
        <div class="trecho"><span class="rotulo">Trecho de origem · página ${esc(c.trecho.pagina)}</span>${esc(c.trecho.texto)}</div>` : ""}
    </article>
    <div class="abaixo">
      ${c ? `<button class="botao roxo" id="continuar-etapa">${s.i + 1 < s.itens.length ? "Continuar" : "Ver resultado"}</button>
        <span class="nota so-pc">Enter</span>`
        : `<span class="nota so-pc">${item.tipo === "multipla" ? "Teclas 1 a 4" : item.tipo === "vf" ? "Teclas V ou F" : "Digite e pressione Enter"}</span>`}
    </div>`;
  tela.querySelectorAll("[data-resposta]").forEach((b) =>
    b.addEventListener("click", () => responderItem(b.dataset.resposta)));
  document.getElementById("form-lacuna")?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const valor = val("resposta-lacuna").trim();
    if (valor) responderItem(valor);
  });
  if (item.tipo === "lacuna" && !c) document.getElementById("resposta-lacuna").focus();
  document.getElementById("continuar-etapa")?.addEventListener("click", avancarItem);
  document.getElementById("sair-etapa").addEventListener("click", sairDaEtapa);
};

async function responderItem(resposta) {
  const s = estado.etapa;
  if (!s || s.ocupado || s.correcao) return;
  s.ocupado = true;
  try {
    const item = s.itens[s.i];
    s.correcao = await api(`/tentativas/${s.tentativa_id}/responder`, {
      metodo: "POST", corpo: { item_id: item.id, resposta },
    });
    s.escolha = resposta;
    if (s.correcao.correta) s.acertos += 1;
    telas.etapa();
  } catch (e) { aviso(e.message); }
  finally { s.ocupado = false; }
}

async function avancarItem() {
  const s = estado.etapa;
  if (!s || !s.correcao || s.ocupado) return;
  if (s.i + 1 < s.itens.length) {
    s.i += 1; s.correcao = null; s.escolha = null;
    telas.etapa();
    return;
  }
  await finalizarEtapa();
}

async function finalizarEtapa() {
  const s = estado.etapa;
  s.ocupado = true;
  try {
    const r = await api(`/tentativas/${s.tentativa_id}/finalizar`, { metodo: "POST" });
    estado.resultadoEtapa = { ...r, etapa_id: s.etapa_id, titulo: s.titulo };
    estado.etapa = null;
    await atualizarEu();
    location.hash = "#/resultado";
  } catch (e) { aviso(e.message); s.ocupado = false; }
}

async function sairDaEtapa() {
  const s = estado.etapa;
  const respondidos = s.i + (s.correcao ? 1 : 0);
  if (respondidos > 0 && !confirm("Sair agora encerra esta tentativa. Os itens sem resposta contam como erro. Sair mesmo assim?")) return;
  if (respondidos > 0) await finalizarEtapa();
  else { estado.etapa = null; location.hash = "#/trilha"; }
}

telas.resultado = function () {
  const r = estado.resultadoEtapa;
  if (!r) { location.hash = "#/trilha"; return; }
  const faltaram = r.acertos_para_passar - r.acertos;
  tela.innerHTML = `
    <section class="destaque resumo-topo">
      ${miolo(r.passou ? "comemorando" : "confuso", 88)}
      <div><h1>${r.passou ? "Etapa concluída!" : "Quase lá"}</h1>
        <p style="margin:0">${esc(r.titulo)}: ${r.acertos} de ${r.total} certos.
          ${r.passou
            ? (r.primeira_conclusao ? "A próxima etapa já está aberta." : "Bom treino! O XP desta etapa já tinha sido ganho.")
            : `Faltaram ${plural(faltaram, "acerto", "acertos")}. Releia os trechos e tente de novo: você não perde nada.`}</p></div>
      <div class="xp-ganho">+${r.xp_ganho}<small>XP ganhos</small></div>
    </section>
    ${r.novas_conquistas.length ? `<section class="cartao" style="margin-top:22px">
        <span class="rotulo roxo" style="color:var(--roxo-2)">${r.novas_conquistas.length === 1 ? "Nova conquista" : "Novas conquistas"}</span>
        <div class="medalhas" style="margin-top:14px">${r.novas_conquistas.map((c) => `<div title="${esc(c.descricao)}">
          <div class="medalha"></div><b>${esc(c.titulo)}</b><span class="nota">${esc(c.descricao)}</span></div>`).join("")}</div>
      </section>` : ""}
    <div class="acao-linha" style="margin-top:22px">
      ${r.passou && r.proxima_etapa_id ? `<button class="botao amarelo" id="proxima">Ir para a próxima etapa</button>` : ""}
      ${r.passou ? "" : `<button class="botao roxo" id="de-novo">Tentar de novo</button>`}
      <a class="botao claro" href="#/trilha">Voltar para a trilha</a>
    </div>`;
  if (r.subiu_de_nivel) aviso(`Você chegou ao nível ${r.nivel}!`);
  document.getElementById("de-novo")?.addEventListener("click", () => comecarEtapa(r.etapa_id));
  document.getElementById("proxima")?.addEventListener("click", () => { location.hash = "#/trilha"; });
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
        <div class="cabeca"><h2>Aparência</h2>
          <div class="opcoes-tema" role="group" aria-label="Tema">
            ${[["auto", "Automático"], ["claro", "Claro"], ["escuro", "Escuro"]].map(([v, nome]) =>
              `<button data-opcao="${v}" aria-pressed="${window.focussTema.escolha === v}">${nome}</button>`).join("")}
          </div></div>
        <p class="nota">Automático segue o tema do seu aparelho. A escolha fica salva neste navegador.</p>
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
  tela.querySelectorAll(".opcoes-tema button").forEach((b) => b.addEventListener("click", () => {
    window.focussTema.definir(b.dataset.opcao);
    tela.querySelectorAll(".opcoes-tema button").forEach((o) =>
      o.setAttribute("aria-pressed", String(o === b)));
  }));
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

/* ---------- atalhos de teclado (sessão, etapa da trilha e tela Hoje) ---------- */
function teclaEtapa(ev) {
  const s = estado.etapa;
  const item = s.itens[s.i];
  const tecla = ev.key.toLowerCase();
  if (s.correcao) {
    if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); avancarItem(); }
  } else if (item.tipo === "multipla" && ["1", "2", "3", "4"].includes(tecla)) {
    ev.preventDefault(); responderItem(String(Number(tecla) - 1));
  } else if (item.tipo === "vf" && (tecla === "v" || tecla === "f")) {
    ev.preventDefault(); responderItem(tecla.toUpperCase());
  }
}
document.addEventListener("keydown", (ev) => {
  if (ev.target.closest("input, textarea, select") || ev.metaKey || ev.ctrlKey || ev.altKey) return;
  const rota = location.hash.replace(/^#\//, "").split("/")[0] || "hoje";
  if (rota === "hoje" && ev.key === "Enter" && document.getElementById("comecar")) {
    ev.preventDefault(); iniciarSessao();
  }
  if (rota === "etapa" && estado.etapa) { teclaEtapa(ev); return; }
  if (rota !== "sessao" || !estado.sessao) return;
  if (!estado.sessao.revelado && (ev.key === " " || ev.key === "Enter")) {
    ev.preventDefault(); revelar();
  } else if (estado.sessao.revelado && ["1", "2", "3", "4"].includes(ev.key)) {
    ev.preventDefault(); responder(["ERREI", "DIFICIL", "BOM", "FACIL"][Number(ev.key) - 1]);
  }
});

rotear();
