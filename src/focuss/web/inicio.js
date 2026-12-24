/* Página inicial (landing), para quem ainda não entrou.

   A ideia: a página sofre do problema que o Focuss resolve. Ela abre barulhenta; ao ligar o
   modo foco o texto cai e as palavras de uma frase saem da bagunça e viram uma pergunta só.
   Usa miolo() e esc() de app.js (chamados só depois que tudo carregou). */
"use strict";

const TEXTO_RUIDO = `A célula é a menor unidade dos seres vivos e cada parte dela tem uma função. A membrana
  controla o que entra e o que sai, enquanto o citoplasma abriga as organelas. O núcleo guarda o material
  genético e coordena a divisão. A mitocôndria libera a energia dos alimentos, e por isso células musculares
  têm muitas delas. O ribossomo produz proteínas a partir das instruções do RNA. O complexo golgiense
  empacota e envia substâncias, e o lisossomo digere o que não serve mais. Nas plantas, o cloroplasto
  captura a luz e produz açúcar, a parede celular dá sustentação e o vacúolo guarda água. Sem energia da
  respiração, a célula para.`;
const PENSAMENTOS = ["será que tranquei a porta?", "só um vídeo rápido", "a prova é quinta ou sexta?",
  "li essa linha três vezes", "que fome", "responder a mensagem de ontem"];
const PERGUNTA = ["A", "mitocôndria", "produz", "a", null, "da", "célula."];
const OPCOES = ["energia", "água", "parede"];
// Sempre a versão mais nova publicada nas Releases do GitHub (o baixar.svg é o QR deste link).
const LINK_APP = "https://github.com/JpLimags/focuss/releases/latest/download/Focuss.apk";
const REGRAS = [
  "As perguntas saem só do seu PDF, e cada uma mostra o trecho de onde veio.",
  "Faltou um dia? A sequência aguenta um descanso por semana.",
  "Seu nível nunca diminui.",
  "Depois de 20 minutos, o Focuss sugere uma pausa.",
  "No modo foco, nada pisca e nada se mexe.",
];

function desenharInicio(tela) {
  const calmo = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const palavras = TEXTO_RUIDO.split(/\s+/);
  const acaso = (i, n) => ((Math.sin(i * 127.1 + n * 311.7) * 43758.5453) % 1 + 1) % 1; // fixo por palavra
  const ruido = Array.from({ length: 4 }, () => palavras).flat().map((p, i) =>
    `<span style="--r:${((acaso(i, 1) - .5) * 9).toFixed(1)}deg;--y:${((acaso(i, 2) - .5) * 14).toFixed(0)}px;` +
    `--d:${(acaso(i, 3) * .5).toFixed(2)}s"${i % 9 === 0 ? ' class="solta"' : ""}>${esc(p)}</span>`).join(" ");

  tela.innerHTML = `
  <div class="lp">
    <section class="lp-heroi" id="lp-heroi">
      <header class="lp-topo">
        <span class="lp-marca">Focuss</span>
        <nav><a href="#/entrar" id="lp-entrar">Entrar</a></nav>
      </header>
      <div class="lp-ruido" aria-hidden="true">${ruido}</div>
      <div class="lp-pensamentos" aria-hidden="true">${PENSAMENTOS.map((p) => `<span>${p}</span>`).join("")}</div>
      <div class="lp-palco">
        <div class="lp-antes" id="lp-antes">
          <h1>Tem matéria demais nesta página.</h1>
          <p>O Focuss lê o PDF da sua aula e te mostra uma coisa de cada vez. Experimente:</p>
        </div>
        <div class="lp-depois" id="lp-depois" hidden></div>
        <button class="lp-chave" id="lp-chave" role="switch" aria-checked="false">
          <span class="lp-trilho"><i></i></span><span id="lp-chave-texto">Ligar o modo foco</span>
        </button>
      </div>
    </section>

    <section class="lp-caminho" id="lp-caminho">
      <h2>Do PDF à memória, em quatro paradas</h2>
      <svg class="lp-linha" aria-hidden="true"><path class="base"/><path class="andado"/></svg>
      <div class="lp-andarilho" id="lp-andarilho" aria-hidden="true">${miolo("feliz", 92)}</div>
      <ol>
        <li><i class="lp-marco"></i><div><h3>Mande o PDF da aula</h3>
          <p>Apostila, slide ou capítulo. Precisa dar para selecionar o texto.</p>
          <div class="lp-folha" aria-hidden="true"><b></b><b></b><b></b><b></b><b></b></div></div></li>
        <li><i class="lp-marco"></i><div><h3>Ele vira etapas curtas</h3>
          <p>Na ordem do material. Acertar 70% de uma abre a próxima.</p>
          <div class="lp-etapas" aria-hidden="true"><span class="feita">páginas 1 a 3</span><span class="atual">páginas 4 a 6</span><span>páginas 7 a 9</span></div></div></li>
        <li><i class="lp-marco"></i><div><h3>Você responde e vê de onde saiu</h3>
          <p>Múltipla escolha, verdadeiro ou falso e lacuna, com correção na hora.</p>
          <blockquote>O núcleo guarda o material genético <mark>e coordena a divisão</mark>. <cite>página 2 do seu PDF</cite></blockquote></div></li>
        <li><i class="lp-marco"></i><div><h3>A matéria volta antes de você esquecer</h3>
          <p>Cada cartão reaparece no dia certo. Se você lembra bem, ele demora mais para voltar.</p>
          <div class="lp-dias"><span style="--v:1">1 dia</span><span style="--v:6">6 dias</span><span style="--v:15">15 dias</span></div></div></li>
      </ol>
    </section>

    <section class="lp-regras" id="lp-regras">
      <h2>Feito para cabeça que viaja</h2>
      <ul>${REGRAS.map((r) => `<li>${r}</li>`).join("")}</ul>
    </section>

    <section class="lp-app" id="lp-app">
      <div>
        <h2>Leve o Miolo no bolso</h2>
        <p>O app para Android tem tudo o que está aqui, com a mesma conta. No iPhone, use pelo navegador.</p>
        <a class="lp-botao" href="${LINK_APP}" id="lp-baixar">Baixar para Android</a>
        <p class="lp-miudo">50 MB, Android 7 ou mais recente. O celular vai pedir permissão para instalar,
          porque o app não vem da Play Store.</p>
      </div>
      <figure><img src="baixar.svg" width="212" height="212" alt="QR code para baixar o app">
        <figcaption>Aponte a câmera do celular</figcaption></figure>
    </section>

    <section class="lp-fim" id="lp-fim">
      <div id="lp-dorminhoco">${miolo("dormindo", 150)}</div>
      <h2>O Miolo só acorda com o seu PDF.</h2>
      <a class="lp-botao" href="#/entrar/cadastro" id="lp-criar">Criar conta</a>
    </section>
  </div>`;

  ligarFoco(calmo);
  ligarCaminho(calmo);
  ligarRegras(calmo);

  const dorminhoco = document.getElementById("lp-dorminhoco");
  const criar = document.getElementById("lp-criar");
  const humor = (h) => () => { dorminhoco.innerHTML = miolo(h, 150); };
  ["mouseenter", "focus"].forEach((e) => criar.addEventListener(e, humor("comemorando")));
  ["mouseleave", "blur"].forEach((e) => criar.addEventListener(e, humor("dormindo")));
  atualizarEu().then((eu) => {   // quem já entrou volta direto ao estudo
    const entrar = document.getElementById("lp-entrar");
    if (!eu || !entrar) return;
    entrar.textContent = "Continuar estudando"; entrar.href = "#/hoje";
    criar.textContent = "Continuar estudando"; criar.href = "#/hoje";
  });
}

/* ---------- abertura: do barulho para uma pergunta só ---------- */
function ligarFoco(calmo) {
  const heroi = document.getElementById("lp-heroi");
  const chave = document.getElementById("lp-chave");
  const antes = document.getElementById("lp-antes");
  const depois = document.getElementById("lp-depois");
  const limpar = (t) => t.toLowerCase().replace(/[.,]/g, "");

  // Uma palavra igual, visível na tela agora: é dela que a palavra da pergunta vai sair.
  const origens = () => {
    const usadas = new Set();
    const tela_ = heroi.getBoundingClientRect();
    const spans = [...heroi.querySelectorAll(".lp-ruido span")].map((el) => ({ el, r: el.getBoundingClientRect() }))
      .filter(({ r }) => r.top > 60 && r.bottom < Math.min(tela_.bottom, innerHeight) && r.left > 0 && r.right < innerWidth);
    return PERGUNTA.map((p) => {
      const iguais = p ? spans.filter(({ el }) => limpar(el.textContent) === limpar(p) && !usadas.has(el)) : [];
      const escolhida = iguais[Math.floor(iguais.length / 2)] || spans[Math.floor(Math.random() * spans.length)];
      if (p && escolhida) usadas.add(escolhida.el);
      return escolhida;
    });
  };

  const ligar = () => {
    const de = calmo ? [] : origens();
    heroi.classList.add("focado");
    antes.hidden = true;
    depois.hidden = false;
    depois.innerHTML = `
      <div id="lp-miolo">${miolo("feliz", 104)}</div>
      <p class="lp-pergunta">${PERGUNTA.map((p) => p ? `<span>${p}</span>` : `<span class="lp-lacuna" id="lp-lacuna"><span class="so-leitor">lacuna</span></span>`).join(" ")}</p>
      <div class="lp-opcoes" role="group" aria-label="Complete a frase">${OPCOES.map((o) => `<button data-opcao="${o}">${o}</button>`).join("")}</div>
      <p class="lp-retorno" id="lp-retorno" role="status"></p>`;
    if (!calmo) depois.querySelectorAll(".lp-pergunta > span").forEach((el, i) => {
      if (!de[i]) return;
      const r = el.getBoundingClientRect();
      const o = de[i].r;
      const x = o.left + o.width / 2 - (r.left + r.width / 2);
      const y = o.top + o.height / 2 - (r.top + r.height / 2);
      el.animate([
        { transform: `translate(${x}px, ${y}px) rotate(${(i % 2 ? 1 : -1) * 8}deg) scale(${(o.height / r.height).toFixed(2)})` },
        { transform: "none" },
      ], { duration: 900, delay: 250 + i * 90, easing: "cubic-bezier(.2, .9, .25, 1)", fill: "backwards" });
    });
    depois.querySelectorAll("[data-opcao]").forEach((b) => b.addEventListener("click", () => responder_(b)));
  };

  const responder_ = (botao) => {
    const certa = botao.dataset.opcao === OPCOES[0];
    const retorno = document.getElementById("lp-retorno");
    document.getElementById("lp-miolo").innerHTML = miolo(certa ? "comemorando" : "confuso", 104);
    botao.classList.add(certa ? "certa" : "errada");
    botao.disabled = true;
    if (!certa) {
      retorno.textContent = "Ainda não. O texto diz: “a mitocôndria libera a energia dos alimentos”.";
      return;
    }
    const lacuna = document.getElementById("lp-lacuna");
    lacuna.textContent = OPCOES[0];
    lacuna.classList.add("cheia");
    depois.querySelectorAll("[data-opcao]").forEach((b) => { b.disabled = true; });
    retorno.innerHTML = `É isso. No seu material funciona igual. <a class="lp-botao" href="#/entrar/cadastro">Criar conta</a>`;
  };

  const desligar = () => {
    heroi.classList.remove("focado");
    antes.hidden = false;
    depois.hidden = true;
  };

  chave.addEventListener("click", () => {
    const ligado = chave.getAttribute("aria-checked") !== "true";
    chave.setAttribute("aria-checked", String(ligado));
    document.getElementById("lp-chave-texto").textContent = ligado ? "Modo foco ligado" : "Ligar o modo foco";
    (ligado ? ligar : desligar)();
  });
}

/* ---------- a trilha: o Miolo anda conforme a página rola ---------- */
function ligarCaminho(calmo) {
  const secao = document.getElementById("lp-caminho");
  const andarilho = document.getElementById("lp-andarilho");
  const [base, andado] = secao.querySelectorAll(".lp-linha path");
  const marcos = [...secao.querySelectorAll(".lp-marco")];
  let total = 0;

  const tracar = () => {
    const s = secao.getBoundingClientRect();
    const pontos = marcos.map((m) => {
      const r = m.getBoundingClientRect();
      return [r.left - s.left + r.width / 2, r.top - s.top + r.height / 2];
    });
    const d = pontos.slice(1).reduce((t, [x, y], i) => {
      const [x0, y0] = pontos[i];
      const meio = (y - y0) * .55;
      return `${t} C${x0} ${y0 + meio} ${x} ${y - meio} ${x} ${y}`;
    }, `M${pontos[0][0]} ${pontos[0][1]}`);
    base.setAttribute("d", d);
    andado.setAttribute("d", d);
    total = base.getTotalLength();
    andado.style.strokeDasharray = total;
    andar();
  };

  const andar = () => {
    if (!total) return;  // o ResizeObserver ainda não traçou o caminho
    // O traçado só desce: achamos por bissecção o ponto na altura do meio da tela.
    const alvo = innerHeight * .55 - secao.getBoundingClientRect().top;
    let a = 0, b = total;
    for (let i = 0; i < 14; i++) {
      const m = (a + b) / 2;
      if (base.getPointAtLength(m).y < alvo) a = m; else b = m;
    }
    const p = base.getPointAtLength(calmo ? 0 : a);
    andado.style.strokeDashoffset = total - (calmo ? total : a);
    andarilho.style.transform = `translate(${p.x}px, ${p.y}px)`;
    marcos.forEach((m) => {
      const y = m.getBoundingClientRect().top - secao.getBoundingClientRect().top;
      m.classList.toggle("passou", calmo || y <= p.y + 4);
    });
  };
  aoRolar(secao, andar);
  const olho = new ResizeObserver(() => { if (secao.isConnected) tracar(); else olho.disconnect(); });
  olho.observe(secao);
}

/* ---------- as regras: só a que está no meio da tela fica acesa ---------- */
function ligarRegras(calmo) {
  const linhas = [...document.querySelectorAll("#lp-regras li")];
  if (calmo) { linhas.forEach((l) => l.classList.add("acesa")); return; }
  aoRolar(linhas[0], () => {
    const meio = innerHeight * .5;
    const distancia = (l) => { const r = l.getBoundingClientRect(); return Math.abs((r.top + r.bottom) / 2 - meio); };
    const perto = linhas.reduce((a, b) => (distancia(b) < distancia(a) ? b : a));
    linhas.forEach((l) => l.classList.toggle("acesa", l === perto));
  });
}

/** Chama fazer() no máximo uma vez por quadro ao rolar; para sozinho quando a tela muda. */
function aoRolar(dono, fazer) {
  let marcado = false;
  const ouvir = () => {
    if (!dono.isConnected) { removeEventListener("scroll", ouvir); return; }
    if (marcado) return;
    marcado = true;
    requestAnimationFrame(() => { marcado = false; if (dono.isConnected) fazer(); });
  };
  addEventListener("scroll", ouvir, { passive: true });
  fazer();
}
