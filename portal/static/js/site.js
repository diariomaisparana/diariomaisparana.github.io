document.querySelectorAll("[data-copiar]").forEach((botao) => {
  const rotulo = botao.textContent;
  botao.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(botao.dataset.copiar);
      botao.textContent = botao.dataset.copiado;
    } catch {
      window.prompt(botao.dataset.manual, botao.dataset.copiar);
    }
    setTimeout(() => (botao.textContent = rotulo), 2500);
  });
});

// Versão estática: a página foi gerada há pouco, então o "há 2 h" é refeito na hora da leitura
function refazerHoras(raiz) {
  if (!("estatico" in document.body.dataset) || document.documentElement.lang !== "pt-BR") return;
  raiz.querySelectorAll(".chamada .fonte time").forEach((hora) => {
    const minutos = Math.floor((Date.now() - new Date(hora.dateTime)) / 60000);
    if (minutos < 1) hora.textContent = "agora";
    else if (minutos < 60) hora.textContent = `há ${minutos} min`;
    else if (minutos < 1440) hora.textContent = `há ${Math.floor(minutos / 60)} h`;
    else if (minutos < 2880) hora.textContent = "ontem";
    else hora.textContent = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "short", year: "numeric", timeZone: "America/Sao_Paulo" }).format(new Date(hora.dateTime)).replaceAll(" de ", " ");
  });
}
refazerHoras(document);

// Versão estática: a busca roda no navegador, sobre busca.json
const indice = document.querySelector("[data-indice]");
const consulta = new URLSearchParams(location.search).get("q")?.trim().slice(0, 100);
if (indice && consulta) {
  const normalizar = (s) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const termos = normalizar(consulta).split(" ").filter(Boolean).slice(0, 8);
  document.querySelector(".pagina-lista h1").textContent = `${indice.dataset.titulo} “${consulta}”`;
  document.querySelector("#q").value = consulta;
  fetch(indice.dataset.indice).then((r) => (r.ok ? r.json() : Promise.reject())).then((itens) => {
    const achados = termos.length ? itens.filter(({ b }) => termos.every((t) => b.includes(t))).slice(0, 60) : [];
    const fila = indice.nextElementSibling;
    fila.innerHTML = achados.map(({ h }) => h).join("");
    fila.hidden = !achados.length;
    refazerHoras(fila);
    indice.textContent = achados.length ? `${achados.length} ${achados.length === 1 ? indice.dataset.um : indice.dataset.varios}` : indice.dataset.nada;
  }).catch(() => { indice.textContent = indice.dataset.falha; });
}

// Primeira execução: espera o cache encher e recarrega
const espera = document.querySelector("[data-aguardando]");
if (espera) {
  let tentativas = 0;
  const consulta = setInterval(async () => {
    tentativas += 1;
    try {
      const { pronto } = await (await fetch(espera.dataset.aguardando)).json();
      if (pronto) {
        clearInterval(consulta);
        location.reload();
      }
    } catch { /* tenta de novo no próximo ciclo */ }
    if (tentativas === 20) {
      clearInterval(consulta);
      espera.textContent = espera.dataset.falha;
    }
  }, 2000);
}

// Versão estática: pautas e pedidos de anúncio saem daqui, pelo Web3Forms ou pelo e-mail do leitor
document.querySelectorAll("form[data-envio]").forEach((form) => {
  const retorno = form.querySelector(".retorno");
  const botao = form.querySelector("[type=submit]");
  const rotulo = botao.textContent;
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const dados = new FormData(form);
    if (dados.get("botcheck")) return;
    if (form.dataset.envio === "email") {
      const linhas = [...form.querySelectorAll(".campo")].map((campo) => {
        const entrada = campo.querySelector("input, select, textarea");
        return entrada.value ? `${campo.querySelector("label").textContent}: ${entrada.value}` : "";
      }).filter(Boolean);
      location.href = `${form.getAttribute("action")}?subject=${encodeURIComponent(dados.get("subject"))}&body=${encodeURIComponent(linhas.join("\r\n"))}`;
      retorno.textContent = form.dataset.email;
      return;
    }
    botao.disabled = true;
    botao.textContent = form.dataset.enviando;
    try {
      const resposta = await fetch(form.action, { method: "POST", body: dados, headers: { Accept: "application/json" } });
      if (!resposta.ok || !(await resposta.json()).success) throw new Error();
      form.reset();
      retorno.textContent = form.dataset.ok;
    } catch {
      retorno.textContent = form.dataset.falha;
    }
    botao.disabled = false;
    botao.textContent = rotulo;
  });
});

// Google AdSense: só carrega em matéria com espaço reservado, na versão publicada e depois da resposta do leitor
const blocos = document.querySelectorAll("ins.adsbygoogle");
const aviso = document.querySelector(".consentimento");
const guardado = () => { try { return localStorage.getItem("anuncios"); } catch { return null; } };
function carregarAnuncios(escolha) {
  if (!blocos.length || window.adsbygoogle || !("estatico" in document.body.dataset)) return;
  window.adsbygoogle = [];
  if (escolha !== "sim") window.adsbygoogle.requestNonPersonalizedAds = 1;
  const script = document.createElement("script");
  script.async = true;
  script.crossOrigin = "anonymous";
  script.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${blocos[0].dataset.adClient}`;
  document.head.append(script);
  blocos.forEach(() => window.adsbygoogle.push({}));
}
if (aviso) {
  if (guardado()) carregarAnuncios(guardado());
  else if (blocos.length) aviso.hidden = false;
  aviso.addEventListener("click", ({ target }) => {
    const escolha = target.dataset.consentir;
    if (!escolha) return;
    try { localStorage.setItem("anuncios", escolha); } catch { /* sem armazenamento, pergunta de novo na próxima página */ }
    aviso.hidden = true;
    carregarAnuncios(escolha);
  });
  document.querySelector("[data-rever-consentimento]")?.addEventListener("click", () => { aviso.hidden = false; });
}

// No celular, deixa o item atual visível nos menus que rolam de lado
for (const atual of document.querySelectorAll(":is(.menu, .editorias) [aria-current]")) {
  const lista = atual.closest("ul");
  lista.scrollLeft = atual.offsetLeft - lista.clientWidth / 2 + atual.offsetWidth / 2;
}
