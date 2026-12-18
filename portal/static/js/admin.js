document.addEventListener("submit", (evento) => {
  const form = evento.target;
  if (form.dataset.confirmar && !window.confirm(form.dataset.confirmar)) {
    evento.preventDefault();
    return;
  }
  if (form.dataset.ocupado) {
    const botao = form.querySelector("button");
    botao.textContent = form.dataset.ocupado;
    botao.disabled = true;
  }
});

// Barra de formatação: "|" marca onde entra o texto selecionado
const corpo = document.getElementById("corpo");
document.querySelectorAll("[data-md]").forEach((botao) => {
  botao.addEventListener("click", () => {
    const [antes, depois] = botao.dataset.md.split("|");
    const { selectionStart: inicio, selectionEnd: fim } = corpo;
    const texto = corpo.value.slice(inicio, fim);
    corpo.setRangeText(antes + texto + depois, inicio, fim, "end");
    const cursor = inicio + antes.length;
    corpo.focus();
    corpo.setSelectionRange(cursor, cursor + texto.length);
    corpo.dispatchEvent(new Event("input", { bubbles: true }));
  });
});

const botaoPrevia = document.querySelector("[data-previa]");
if (botaoPrevia) {
  const previa = document.getElementById("previa");
  botaoPrevia.addEventListener("click", async () => {
    const abrir = previa.hidden;
    if (abrir) {
      const dados = new FormData();
      dados.append("csrf", document.querySelector("[name=csrf]").value);
      dados.append("corpo", corpo.value);
      const resposta = await fetch(botaoPrevia.dataset.previa, { method: "POST", body: dados });
      if (!resposta.ok || resposta.redirected) {
        window.alert("Sua sessão expirou. Copie o texto, entre de novo e continue.");
        return;
      }
      previa.innerHTML = await resposta.text(); // HTML já higienizado no servidor
    }
    previa.hidden = !abrir;
    corpo.hidden = abrir;
    botaoPrevia.setAttribute("aria-pressed", String(abrir));
    botaoPrevia.textContent = abrir ? "Voltar ao texto" : "Prévia";
  });
}

// Avisa antes de sair com texto não salvo
const rascunho = document.querySelector("[data-rascunho]");
if (rascunho) {
  let alterado = false;
  rascunho.addEventListener("input", () => (alterado = true));
  rascunho.addEventListener("submit", () => (alterado = false));
  window.addEventListener("beforeunload", (e) => { if (alterado) e.preventDefault(); });
}

document.querySelectorAll("[data-cor]").forEach((seletor) => {
  const campo = document.getElementById(seletor.dataset.cor);
  seletor.addEventListener("input", () => (campo.value = seletor.value.toUpperCase()));
  campo.addEventListener("input", () => {
    if (/^#[0-9a-f]{6}$/i.test(campo.value)) seletor.value = campo.value;
  });
});
