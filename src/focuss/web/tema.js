// Tema antes do primeiro desenho (sem piscar claro->escuro). Escolha salva no aparelho:
// "auto" (segue o sistema), "claro" ou "escuro". app.js chama focussTema.definir().
window.focussTema = (() => {
  const sistema = matchMedia("(prefers-color-scheme: dark)");
  let escolha = "auto";
  try { escolha = localStorage.getItem("focuss-tema") || "auto"; } catch (e) {}
  const aplicar = () => {
    const escuro = escolha === "escuro" || (escolha === "auto" && sistema.matches);
    document.documentElement.dataset.tema = escuro ? "escuro" : "claro";
  };
  sistema.addEventListener("change", aplicar);
  aplicar();
  return {
    get escolha() { return escolha; },
    definir(nova) {
      escolha = nova;
      try { localStorage.setItem("focuss-tema", nova); } catch (e) {}
      aplicar();
    },
  };
})();
