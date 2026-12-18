// Carregado no <head>, antes das imagens: se uma foto externa falhar (ou for um
// pixel de rastreamento), ela sai e o fundo com o nome da fonte aparece.
for (const evento of ["error", "load"]) {
  document.addEventListener(evento, ({ target }) => {
    if (target.matches?.(".foto img") && (evento === "error" || target.naturalWidth < 2)) target.remove();
  }, true);
}
