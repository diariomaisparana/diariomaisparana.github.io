"""Idioma da interface pública.

Os templates trazem o texto em português dentro de t("..."). Com a opção
"idioma" em "en", t() devolve a tradução abaixo. O painel fica sempre em
português. Matérias, categorias e textos institucionais são conteúdo: ficam no
banco, no idioma em que foram escritos.
"""
from flask import has_request_context, request

from . import whitelabel

IDIOMAS = {"pt": "Português", "en": "Inglês"}

EN = {
    # Topo, menu e rodapé
    "Ir para o conteúdo": "Skip to content",
    "página inicial": "home page",
    "Buscar notícias": "Search news",
    "Buscar": "Search",
    "Editorias": "Sections",
    "Capa": "Home",
    "Editorias no rodapé": "Footer sections",
    "Giro de Notícias": "News Roundup",
    "Institucional": "About us",
    "Sobre o portal": "About the site",
    "Expediente e política editorial": "Masthead and editorial policy",
    "Contato e envio de pauta": "Contact and story tips",
    "As chamadas marcadas com seta pertencem aos veículos de origem.":
        "Headlines marked with an arrow belong to their original publishers.",
    # Capa e listas
    "Últimas notícias": "Latest news",
    "Buscando as primeiras notícias nas fontes. A página recarrega sozinha em alguns segundos.":
        "Fetching the first headlines. This page will reload in a few seconds.",
    "Não foi possível buscar notícias agora. Verifique a conexão e recarregue a página.":
        "We could not fetch the news right now. Check your connection and reload the page.",
    "Ver todas": "See all",
    "abre no site": "opens on",
    "abre em outra aba": "opens in a new tab",
    "Nenhuma chamada por aqui no momento. Volte em alguns minutos ou veja as outras editorias.":
        "Nothing here at the moment. Come back in a few minutes or browse the other sections.",
    "Páginas": "Pages",
    "Página": "Page",
    "Mais recentes": "Newer",
    "Mais antigas": "Older",
    # Busca
    "Busca": "Search",
    "Resultados para": "Results for",
    "Digite um assunto no campo de busca, no topo da página.": "Type a topic in the search box at the top of the page.",
    "Nada encontrado. Tente menos palavras ou um termo mais geral, como “indústria” ou “energia”.":
        "Nothing found. Try fewer words or a broader term, such as “industry” or “energy”.",
    "resultado": "result",
    "resultados": "results",
    # Matéria
    "Rascunho. Só você, conectado ao painel, vê esta página.": "Draft. Only you, signed in to the admin panel, can see this page.",
    "Por": "By",
    "Redação": "Newsroom",
    "min de leitura": "min read",
    "Compartilhar": "Share",
    "Copiar link": "Copy link",
    "Link copiado": "Link copied",
    "Copie o link:": "Copy the link:",
    "Leia também": "Read next",
    # Contato
    "Contato": "Contact",
    "Sugira uma reportagem, aponte uma correção ou fale com a redação.":
        "Suggest a story, point out a correction or talk to the newsroom.",
    "Se preferir, escreva para": "You can also write to",
    "Escreva para": "Write to",
    "O e-mail da redação será publicado aqui em breve.": "The newsroom email will be listed here soon.",
    "Não preencha": "Leave this empty",
    "Nome": "Name",
    "E-mail": "Email",
    "Assunto": "Subject",
    "Mensagem": "Message",
    "Usamos seus dados apenas para responder a esta mensagem.": "We use your details only to reply to this message.",
    "Enviar mensagem": "Send message",
    "Informe seu nome.": "Enter your name.",
    "Informe um e-mail válido, como nome@empresa.com.br.": "Enter a valid email address, such as name@company.com.",
    "Resuma o assunto em até 160 caracteres.": "Enter a subject of 3 to 160 characters.",
    "Escreva entre 20 e 5.000 caracteres.": "Write between 20 and 5,000 characters.",
    "Mensagem enviada. A redação vai ler e responder pelo e-mail informado, se for o caso.":
        "Message sent. The newsroom will read it and reply by email if needed.",
    # Erros
    "Página não encontrada": "Page not found",
    "O endereço pode ter mudado ou a matéria saiu do ar.": "The address may have changed or the article is no longer available.",
    "Não foi possível concluir": "We could not complete this",
    "Sua sessão expirou. Volte, recarregue a página e envie de novo.": "Your session expired. Go back, reload the page and send it again.",
    "Arquivo muito grande": "File too large",
    "Envie uma imagem de até 8 MB.": "Upload an image of up to 8 MB.",
    "Algo deu errado": "Something went wrong",
    "Recarregue a página em alguns instantes.": "Reload the page in a moment.",
    "Ir para a capa": "Go to the home page",
}


def atual():
    if has_request_context() and request.path.startswith("/admin"):
        return "pt"
    return whitelabel.ler()["idioma"]


def t(texto):
    return EN.get(texto, texto) if atual() == "en" else texto
