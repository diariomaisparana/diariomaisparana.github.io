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
    "Portais da rede": "Our portals",
    "Estados": "States",
    "Nos estados": "Across the states",
    "Destaques": "Highlights",
    "Mais notícias": "More news",
    "Editorias no rodapé": "Footer sections",
    "Giro de Notícias": "News Roundup",
    "Institucional": "About us",
    "Sobre o portal": "About the site",
    "Expediente e política editorial": "Masthead and editorial policy",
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
    # Pautas e anúncios
    "Pautas e anúncios": "Tips and advertising",
    "Sugira uma reportagem ou divulgue sua empresa no portal.": "Suggest a story or advertise your business.",
    "Conte uma história que merece virar notícia ou divulgue sua empresa para quem acompanha o Brasil e os estados.":
        "Tell us a story worth reporting, or promote your business to people who follow Brazil and its states.",
    "Sugira uma pauta": "Suggest a story",
    "Toda sugestão é lida pela redação. Sugerir uma pauta é gratuito e não garante a publicação.":
        "The newsroom reads every tip. Suggesting a story is free and does not guarantee publication.",
    "Ajuda muito informar": "It helps to tell us",
    "o que aconteceu, onde e quando": "what happened, where and when",
    "quem pode confirmar ou dar entrevista": "who can confirm it or give an interview",
    "links para documentos, fotos ou vídeos": "links to documents, photos or videos",
    "Pauta": "Story tip",
    "Anúncio": "Advertising",
    "Sugestão de pauta": "Story tip",
    "Correção de matéria": "Correction",
    "Outro assunto": "Something else",
    "Enviar sugestão": "Send tip",
    "O canal de envio abre em breve.": "This channel opens soon.",
    "Anuncie no portal": "Advertise with us",
    "São no máximo dois anúncios por página, sem janelas, sem som e sempre identificados. Menos disputa por atenção para quem anuncia e leitura tranquila para quem lê.":
        "At most two ads per page, no pop-ups, no sound, always labelled. Less competition for advertisers and calm reading for everyone.",
    "Banner": "Banner",
    "Imagem com link para o seu site, no portal inteiro ou só na página do estado que interessa ao seu negócio.":
        "An image that links to your site, on the whole portal or only on the state page that matters to you.",
    "Conteúdo patrocinado": "Sponsored content",
    "Conteúdo patrocinado por": "Sponsored by",
    "Matéria sobre a sua empresa, publicada com o aviso “Conteúdo patrocinado” e o seu nome.":
        "An article about your company, published with a “Sponsored content” notice and your name.",
    "Ainda não sei": "Not sure yet",
    "Empresa": "Company",
    "Telefone": "Phone",
    "opcional": "optional",
    "Formato": "Format",
    "Região": "Region",
    "Onde anunciar": "Where to advertise",
    "Portal inteiro": "Whole portal",
    "Capa nacional": "National home page",
    "O que você quer divulgar": "What you want to promote",
    "Pedir proposta": "Request a quote",
    "Não preencha": "Leave this empty",
    "Nome": "Name",
    "E-mail": "Email",
    "Assunto": "Subject",
    "Mensagem": "Message",
    "Usamos seus dados apenas para responder a esta mensagem.": "We use your details only to reply to this message.",
    "Informe seu nome.": "Enter your name.",
    "Informe um e-mail válido, como nome@empresa.com.br.": "Enter a valid email address, such as name@company.com.",
    "Informe o nome da empresa.": "Enter the company name.",
    "Use até 40 caracteres.": "Use up to 40 characters.",
    "Escolha uma opção da lista.": "Choose an option from the list.",
    "Escreva entre 20 e 5.000 caracteres.": "Write between 20 and 5,000 characters.",
    "Mensagem enviada. A redação vai ler e responder pelo e-mail informado, se for o caso.":
        "Message sent. The newsroom will read it and reply by email if needed.",
    "Seu aplicativo de e-mail abriu com a mensagem pronta. Falta só enviar.":
        "Your email app opened with the message ready. You only need to send it.",
    "A mensagem não saiu. Confira sua conexão e tente de novo. O que você escreveu continua aqui.":
        "The message was not sent. Check your connection and try again. Your text is still here.",
    "Enviando…": "Sending…",
    # Publicidade e privacidade
    "Publicidade": "Advertisement",
    "Anúncios": "Advertisements",
    "Sua empresa pode aparecer aqui, sem atrapalhar a leitura.": "Your company could be here, without getting in the way.",
    "Política de privacidade": "Privacy policy",
    "Privacidade": "Privacy",
    "Usamos cookies do Google para mostrar anúncios. Você aceita anúncios personalizados?":
        "We use Google cookies to show ads. Do you accept personalized ads?",
    "Saiba mais": "Learn more",
    "Só os não personalizados": "Only non-personalized",
    "Aceitar": "Accept",
    "Rever minha escolha sobre cookies": "Review my cookie choice",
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
