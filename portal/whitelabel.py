"""Camada white-label.

PADRAO, CATEGORIAS, ESTADOS e FONTES valem apenas para a primeira execução. Depois disso,
tudo é editado no painel e fica no banco. Para criar outro portal, copie o
projeto, altere estes valores (ou use o painel) e troque o logotipo.
"""
import re

from flask import g

from . import db
from .texto import normalizar

PADRAO = {
    "nome": "Portal Diário + Brasil",
    "slogan": "Notícias do Brasil e dos estados, todos os dias",
    # Idioma da interface pública: "pt" ou "en" (ver idioma.py)
    "idioma": "pt",
    # Primária: menu, tarjas e links sobre branco. Destaque: detalhes sobre o topo.
    # Nas páginas dos estados, as duas saem da cor do estado
    "cor_primaria": "#1E771F",
    "cor_destaque": "#1E771F",
    # Topo e área da manchete: cor e imagem que fica sobre ela, o mapa claro da arte das logos
    "cor_topo": "#FFFFFF",
    "fundo": "/static/img/fundo.webp",
    "logo": "/static/img/logo-brasil.png",
    # Recebimento de pautas e pedidos de anúncio na versão publicada (ver README)
    "email_contato": "",
    "formulario_chave": "",
    # Google AdSense, exibido só dentro das matérias próprias (ver publicidade.py)
    "adsense_cliente": "",
    "adsense_bloco_1": "",
    "adsense_bloco_2": "",
    "cache_ttl_minutos": "30",
    # Chamadas com estes termos ganham preferência na capa e nas páginas dos estados
    "termos_prioritarios": (
        "governo, governador, governadora, presidente, Congresso, Câmara, Senado, STF, eleições, ministro, ministra, ministério, "
        "economia, inflação, PIB, Selic, juros, dólar, emprego, empregos, salário mínimo, INSS, Imposto de Renda, Pix, "
        "saúde, vacina, vacinação, SUS, dengue, educação, Enem, escolas, universidade, concurso, "
        "investimento, investimentos, indústria, agronegócio, exportações, energia, tecnologia, inteligência artificial, "
        "obras, rodovia, rodovias, transporte, turismo, meio ambiente, chuva, chuvas, temporal, previsão do tempo, Defesa Civil"
    ),
    # Na capa, dentro dos assuntos preferidos, o que cita estes lugares vem primeiro
    "termos_locais": "Brasil, brasileiro, brasileira, brasileiros, brasileiras, país, nacional, Brasília",
    # Chamadas com estes termos nunca aparecem
    "termos_bloqueados": (
        "Lotofácil, Quina, Mega-Sena, Mega da Virada, Lotomania, Dupla Sena, Timemania, Dia de Sorte, Super Sete, loterias, "
        "horóscopo, BBB, onde assistir, suicídio, obituário, sepultamentos, homicídio, estupro, estuprada, estuprador, "
        "abuso sexual, tortura"
    ),
    "rodape": (
        "O {portal} reúne as notícias do Brasil e dos estados. "
        "Publicamos matérias próprias e chamadas de outros veículos, sempre com "
        "crédito e link para a matéria original."
    ),
    "pagina_sobre": """O {portal} é um portal de notícias gerais. A capa acompanha o que acontece no país, e cada estado da rede tem a sua própria página.

## A rede

- **Portal Diário + Brasil:** política, economia, saúde, educação, tecnologia, esportes, cultura e mundo
- **Portal Diário + Paraná**
- **Portal Diário + São Paulo**
- **Portal Diário + Catarinense**
- **Portal Diário + Gaúcho**
- **Portal Diário + Capixaba**

## O que você encontra aqui

**Chamadas de outros veículos.** Mostramos título, resumo curto e imagem, com o nome da fonte. Elas trazem uma seta ao lado do título, e a leitura completa acontece no site original.

**Matérias que abrem aqui.** São textos completos, produzidos e assinados pela redação da rede.

## Participe

Tem uma história para contar ou quer divulgar sua empresa? Veja a página de [pautas e anúncios](/participe).""",
    "pagina_expediente": """## Expediente

**Redação:** {portal}

## Política editorial

**Conteúdo próprio.** As matérias que abrem dentro do portal são autorais, escritas e revisadas pela nossa redação. Dados e pesquisas citados trazem a fonte no próprio texto. Quando uma matéria usa informações fornecidas pela empresa retratada, o texto avisa.

**Conteúdo de terceiros.** Nas chamadas de outros veículos exibimos apenas título, resumo curto, imagem e link. Os direitos pertencem aos veículos de origem. Se a sua publicação não deseja aparecer aqui, escreva pela página de [pautas e anúncios](/participe).

**Publicidade.** Anúncios aparecem sempre com a indicação "Publicidade" ou "Anúncios". Conteúdo pago por uma empresa sai com o aviso "Conteúdo patrocinado" e o nome de quem pagou. Anunciantes não interferem nas demais matérias.

**Correções.** Erros são corrigidos assim que confirmados. Avise pela página de [pautas e anúncios](/participe) e informe o endereço da matéria.""",
    "pagina_privacidade": """Esta página explica quais dados o {portal} usa e por quê. Não é preciso criar conta para ler o portal.

## Mensagens que você envia

O formulário de pautas e anúncios pede nome, e-mail e o texto da mensagem. O telefone é opcional. Usamos esses dados apenas para avaliar e responder ao contato. A entrega da mensagem ao nosso e-mail pode ser feita pelo serviço [Web3Forms](https://web3forms.com/privacy).

## Dados técnicos de acesso

O portal fica hospedado no [GitHub Pages](https://docs.github.com/pt/site-policy/privacy-policies/github-general-privacy-statement), usa fontes do Google Fonts e carrega as fotos das chamadas direto dos veículos de origem. Ao abrir uma página, esses serviços recebem dados como o endereço IP e o tipo de navegador.

## Publicidade e cookies

Os anúncios vendidos diretamente pelo portal são imagens com link e não usam cookies.

Matérias próprias também podem exibir anúncios do Google AdSense. O Google e seus parceiros usam cookies para mostrar anúncios e podem levar em conta suas visitas a este e a outros sites. Nesse caso, um aviso pergunta se você aceita anúncios personalizados, e nada do Google AdSense é carregado antes da sua resposta. Veja [como o Google usa esses dados](https://policies.google.com/technologies/partner-sites?hl=pt-BR) e ajuste suas preferências nas [configurações de anúncios](https://myadcenter.google.com/).

O navegador guarda apenas a sua resposta a esse aviso.

## Seus direitos

A Lei Geral de Proteção de Dados (Lei 13.709/2018) garante o direito de saber quais dados temos sobre você, corrigir e pedir a exclusão. Faça o pedido pela página de [pautas e anúncios](/participe), na opção "Outro assunto".""",
}

# (nome, slug)
CATEGORIAS = [
    ("Política", "politica"),
    ("Economia", "economia"),
    ("Cotidiano", "cotidiano"),
    ("Saúde", "saude"),
    ("Educação", "educacao"),
    ("Tecnologia", "tecnologia"),
    ("Esportes", "esportes"),
    ("Cultura", "cultura"),
    ("Mundo", "mundo"),
]

# Endereços antigos, de quando o portal era só do Paraná
MUDARAM = {
    "/categoria/parana": "/parana",
    "/categoria/industria-4-0": "/categoria/tecnologia",
    "/categoria/tecnologia-ia": "/categoria/tecnologia",
    "/categoria/mercado-de-trabalho": "/categoria/economia",
    "/contato": "/participe",
}

# Cada estado tem página, logotipo e cor próprios. Os termos põem primeiro o que cita o estado
ESTADOS = [
    {"nome": "Paraná", "slug": "parana", "marca": "Portal Diário + Paraná", "titulo": "Notícias do Paraná", "cor": "#1E771F",
     "termos": "Paraná, paranaense, paranaenses, Curitiba, Londrina, Maringá, Cascavel, Ponta Grossa, Foz do Iguaçu, Guarapuava, "
               "Toledo, Paranaguá, São José dos Pinhais, Araucária, Apucarana, Umuarama, Pato Branco, Francisco Beltrão, "
               "Telêmaco Borba, Copel, Fiep, Sanepar, Itaipu, Alep"},
    {"nome": "São Paulo", "slug": "sao-paulo", "marca": "Portal Diário + São Paulo", "titulo": "Notícias de São Paulo", "cor": "#C40709",
     "termos": "São Paulo, SP, paulista, paulistas, paulistano, paulistana, Campinas, Santos, Guarulhos, Osasco, Ribeirão Preto, "
               "Sorocaba, Jundiaí, São Bernardo do Campo, Santo André, São José dos Campos, Piracicaba, Bauru, Franca, Guarujá, "
               "Alesp, Sabesp, CPTM, Metrô"},
    {"nome": "Santa Catarina", "slug": "santa-catarina", "marca": "Portal Diário + Catarinense", "titulo": "Notícias de Santa Catarina",
     "cor": "#308440",
     "termos": "Santa Catarina, SC, catarinense, catarinenses, Florianópolis, Joinville, Blumenau, Chapecó, Criciúma, Itajaí, "
               "Balneário Camboriú, Jaraguá do Sul, Lages, São José, Palhoça, Brusque, Tubarão, Itapema, Alesc, Celesc, Fiesc"},
    {"nome": "Rio Grande do Sul", "slug": "rio-grande-do-sul", "marca": "Portal Diário + Gaúcho", "titulo": "Notícias do Rio Grande do Sul",
     "cor": "#01923F",
     "termos": "Rio Grande do Sul, RS, gaúcho, gaúcha, gaúchos, gaúchas, Porto Alegre, Caxias do Sul, Pelotas, Canoas, Santa Maria, "
               "Gravataí, Novo Hamburgo, São Leopoldo, Passo Fundo, Rio Grande, Gramado, Canela, Uruguaiana, Bento Gonçalves, "
               "Guaíba, Corsan, Fiergs"},
    {"nome": "Espírito Santo", "slug": "espirito-santo", "marca": "Portal Diário + Capixaba", "titulo": "Notícias do Espírito Santo",
     "cor": "#64B6F4",
     "termos": "Espírito Santo, ES, capixaba, capixabas, Vitória, Vila Velha, Serra, Cariacica, Guarapari, Linhares, Colatina, "
               "Cachoeiro de Itapemirim, São Mateus, Aracruz, Viana, Anchieta, Cesan, Findes"},
]

# (nome, url, slug da categoria ou "uf:" e o slug do estado, ativa). O nome aparece nas chamadas
FONTES = [
    ("G1", "https://g1.globo.com/rss/g1/", "", 1),
    ("CNN Brasil", "https://www.cnnbrasil.com.br/feed/", "", 1),
    ("Metrópoles", "https://www.metropoles.com/brasil/feed", "", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/politica/feed.xml", "politica", 1),
    ("G1 Política", "https://g1.globo.com/rss/g1/politica/", "politica", 1),
    ("Agência Câmara", "https://www.camara.leg.br/noticias/rss/ultimas-noticias", "politica", 1),
    ("Poder360", "https://www.poder360.com.br/feed/", "", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml", "economia", 1),
    ("G1 Economia", "https://g1.globo.com/rss/g1/economia/", "economia", 1),
    ("InfoMoney", "https://www.infomoney.com.br/feed/", "economia", 1),
    ("G1 Trabalho e Carreira", "https://g1.globo.com/rss/g1/trabalho-e-carreira/", "economia", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/geral/feed.xml", "cotidiano", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/justica/feed.xml", "cotidiano", 1),
    ("Folha de S.Paulo", "https://feeds.folha.uol.com.br/cotidiano/rss091.xml", "cotidiano", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/saude/feed.xml", "saude", 1),
    ("G1 Saúde", "https://g1.globo.com/rss/g1/saude/", "saude", 1),
    ("Folha de S.Paulo", "https://feeds.folha.uol.com.br/equilibrioesaude/rss091.xml", "saude", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/educacao/feed.xml", "educacao", 1),
    ("G1 Educação", "https://g1.globo.com/rss/g1/educacao/", "educacao", 1),
    ("Folha de S.Paulo", "https://feeds.folha.uol.com.br/educacao/rss091.xml", "educacao", 1),
    ("G1 Tecnologia", "https://g1.globo.com/rss/g1/tecnologia/", "tecnologia", 1),
    ("Canaltech", "https://canaltech.com.br/rss/", "tecnologia", 1),
    ("Olhar Digital", "https://olhardigital.com.br/feed/", "tecnologia", 1),
    ("ge", "https://ge.globo.com/rss/ge/", "esportes", 1),
    ("Gazeta Esportiva", "https://www.gazetaesportiva.com/feed/", "esportes", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/esportes/feed.xml", "esportes", 1),
    ("G1 Pop & Arte", "https://g1.globo.com/rss/g1/pop-arte/", "cultura", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/cultura/feed.xml", "cultura", 1),
    ("G1 Mundo", "https://g1.globo.com/rss/g1/mundo/", "mundo", 1),
    ("BBC News Brasil", "https://feeds.bbci.co.uk/portuguese/rss.xml", "mundo", 1),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/internacional/feed.xml", "mundo", 1),
    # Paraná
    ("Agência Estadual de Notícias", "https://www.parana.pr.gov.br/rss.xml", "uf:parana", 1),
    ("G1 Paraná", "https://g1.globo.com/rss/g1/pr/parana/", "uf:parana", 1),
    ("Tribuna do Paraná", "https://www.tribunapr.com.br/feed/", "uf:parana", 1),
    ("RIC", "https://ric.com.br/feed/", "uf:parana", 1),
    ("Bem Paraná", "https://www.bemparana.com.br/feed/", "uf:parana", 1),
    ("Economia PR", "https://economiapr.com.br/feed/", "uf:parana", 1),
    # São Paulo
    ("Agência SP", "https://www.agenciasp.sp.gov.br/feed/", "uf:sao-paulo", 1),
    ("G1 São Paulo", "https://g1.globo.com/rss/g1/sp/sao-paulo/", "uf:sao-paulo", 1),
    ("G1 Campinas", "https://g1.globo.com/rss/g1/sp/campinas-regiao/", "uf:sao-paulo", 1),
    ("G1 Santos", "https://g1.globo.com/rss/g1/sp/santos-regiao/", "uf:sao-paulo", 1),
    ("G1 Ribeirão Preto", "https://g1.globo.com/rss/g1/sp/ribeirao-preto-franca/", "uf:sao-paulo", 1),
    ("Veja São Paulo", "https://vejasp.abril.com.br/feed/", "uf:sao-paulo", 1),
    ("Repórter Diário", "https://www.reporterdiario.com.br/feed", "uf:sao-paulo", 1),
    # Santa Catarina
    ("G1 Santa Catarina", "https://g1.globo.com/rss/g1/sc/santa-catarina/", "uf:santa-catarina", 1),
    ("ND Mais", "https://ndmais.com.br/feed/", "uf:santa-catarina", 1),
    ("NSC Total", "https://www.nsctotal.com.br/feed", "uf:santa-catarina", 1),
    ("OCP News", "https://ocp.news/feed", "uf:santa-catarina", 1),
    ("SC Todo Dia", "https://www.sctododia.com.br/feed", "uf:santa-catarina", 1),
    # Rio Grande do Sul
    ("G1 Rio Grande do Sul", "https://g1.globo.com/rss/g1/rs/rio-grande-do-sul/", "uf:rio-grande-do-sul", 1),
    ("O Sul", "https://www.osul.com.br/feed/", "uf:rio-grande-do-sul", 1),
    ("Sul21", "https://sul21.com.br/feed/", "uf:rio-grande-do-sul", 1),
    ("Rádio Guaíba", "https://guaiba.com.br/feed/", "uf:rio-grande-do-sul", 1),
    ("ABC Mais", "https://www.abcmais.com/feed/", "uf:rio-grande-do-sul", 1),
    ("Agora RS", "https://agorars.com/feed/", "uf:rio-grande-do-sul", 1),
    # Espírito Santo
    ("G1 Espírito Santo", "https://g1.globo.com/rss/g1/es/espirito-santo/", "uf:espirito-santo", 1),
    ("A Gazeta", "https://www.agazeta.com.br/rss", "uf:espirito-santo", 1),
    ("Folha Vitória", "https://www.folhavitoria.com.br/feed/", "uf:espirito-santo", 1),
    ("ES Hoje", "https://eshoje.com.br/feed/", "uf:espirito-santo", 1),
    ("ES Brasil", "https://esbrasil.com.br/feed/", "uf:espirito-santo", 1),
    ("Século Diário", "https://www.seculodiario.com.br/feed/", "uf:espirito-santo", 1),
]


def ler():
    """Configurações atuais, uma leitura por requisição."""
    if "cfg" not in g:
        g.cfg = {**PADRAO, **{r["chave"]: r["valor"] for r in db.todos("SELECT chave, valor FROM configuracoes")}}
    return g.cfg


def salvar(valores):
    for chave, valor in valores.items():
        db.executar("INSERT INTO configuracoes (chave, valor) VALUES (?, ?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor", chave, valor)
    g.pop("cfg", None)


def categorias():
    return db.todos("SELECT * FROM categorias ORDER BY ordem, nome")


def estados():
    return db.todos("SELECT * FROM estados ORDER BY ordem, nome")


def marca():
    """Nome, logotipo e assinatura da página aberta: os do estado ou os do portal."""
    cfg, uf = ler(), g.get("estado")
    if not uf:
        return {"nome": cfg["nome"], "logo": cfg["logo"], "slogan": cfg["slogan"], "social": "social-brasil.png"}
    return {"nome": uf["marca"], "logo": uf["logo"], "slogan": uf["titulo"], "social": f"social-{uf['slug']}.png"}


def canal_aberto():
    """Diz se a versão publicada tem para onde mandar pautas e pedidos de anúncio."""
    cfg = ler()
    return bool(cfg["formulario_chave"] or cfg["email_contato"])


def texto(chave):
    cfg = ler()
    return cfg[chave].replace("{portal}", cfg["nome"])


def separar(lista):
    """Termos separados por vírgulas, já normalizados para comparar com a coluna busca."""
    return [t for t in (normalizar(p) for p in lista.split(",")) if t]


def termos(chave):
    return separar(ler()[chave])


def cor_valida(valor):
    return bool(re.fullmatch(r"#[0-9a-fA-F]{6}", valor or ""))


def _luz(cor):
    canais = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, gr, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * r + 0.7152 * gr + 0.0722 * b


def _razao(cor, outra):
    a, b = sorted((_luz(cor), _luz(outra)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _contraste(cor):
    """Preto ou branco, o que tiver melhor contraste sobre a cor (WCAG)."""
    return "#ffffff" if _razao(cor, "#ffffff") >= _razao(cor, "#000000") else "#10151f"


def _legivel(cor, fundo):
    """Aproxima a cor do preto ou do branco até ela servir para texto pequeno sobre o fundo."""
    alvo = 0 if _luz(fundo) > 0.18 else 255
    base = [int(cor[i:i + 2], 16) for i in (1, 3, 5)]
    for passo in range(21):
        nova = "#" + "".join(f"{round(c + (alvo - c) * passo / 20):02X}" for c in base)
        if _razao(nova, fundo) >= 4.6:
            return nova
    return nova


def tema(cfg, uf=None):
    primaria = _legivel(uf["cor"], "#ffffff") if uf else cfg["cor_primaria"]
    # No topo claro, o texto também passa sobre o cinza do mapa
    fundo = "#F0F0F0" if _luz(cfg["cor_topo"]) > 0.87 else cfg["cor_topo"]
    destaque = _legivel(uf["cor"], fundo) if uf else cfg["cor_destaque"]
    return {
        "primaria": primaria,
        "sobre_primaria": _contraste(primaria),
        "destaque": destaque,
        "sobre_destaque": _contraste(destaque),
        "topo": cfg["cor_topo"],
        "sobre_topo": _contraste(cfg["cor_topo"]),
    }
