"""Camada white-label.

PADRAO, CATEGORIAS e FONTES valem apenas para a primeira execução. Depois disso,
tudo é editado no painel e fica no banco. Para criar outro portal, copie o
projeto, altere estes valores (ou use o painel) e troque o logotipo.
"""
import re

from flask import g

from . import db
from .texto import normalizar

PADRAO = {
    "nome": "Portal Diário + Paraná",
    "slogan": "Indústria, tecnologia e negócios do Paraná, todos os dias",
    # Idioma da interface pública: "pt" ou "en" (ver idioma.py)
    "idioma": "pt",
    # Primária: menu, tarjas e links sobre branco. Destaque: detalhes sobre o topo escuro
    "cor_primaria": "#1E771F",
    "cor_destaque": "#6CCB6E",
    # Topo e área da manchete: cor e imagem que fica sobre ela. O resto do portal é branco
    "cor_topo": "#2D2D46",
    "fundo": "/static/img/fundo.webp",
    "logo": "/static/img/logo.png",
    "email_contato": "",
    "cache_ttl_minutos": "30",
    # Chamadas com estes termos ganham preferência na capa
    "termos_prioritarios": (
        "indústria, industrial, indústrias, fábrica, fábricas, automação, robô, robôs, robótica, inteligência artificial, "
        "IA, sensores, semicondutores, chips, manufatura, produção, energia, elétrica, investimento, investimentos, "
        "exportações, emprego, empregos, qualificação, Senai, logística, agronegócio, startups, tecnologia, infraestrutura, "
        "PIB, data center, data centers, cibersegurança, software"
    ),
    # Dentro dos assuntos preferidos, o que cita estes lugares vem primeiro
    "termos_locais": (
        "Paraná, paranaense, paranaenses, Curitiba, Londrina, Maringá, Cascavel, Ponta Grossa, Foz do Iguaçu, Guarapuava, "
        "Toledo, Paranaguá, São José dos Pinhais, Araucária, Apucarana, Umuarama, Pato Branco, Francisco Beltrão, "
        "Telêmaco Borba, Ortigueira, Copel, Fiep, Sanepar, Itaipu"
    ),
    # Chamadas com estes termos nunca aparecem
    "termos_bloqueados": (
        "Lotofácil, Quina, Mega-Sena, Lotomania, Dupla Sena, Timemania, Dia de Sorte, Super Sete, loterias, horóscopo, BBB, "
        "novela, futebol, onde assistir, suicídio, obituário, "
        "sepultamentos, homicídio, estupro, tortura"
    ),
    "rodape": (
        "O {portal} acompanha a indústria, a tecnologia e os negócios do Paraná. "
        "Publicamos matérias próprias e reunimos chamadas de outros veículos, sempre com "
        "crédito e link para a matéria original."
    ),
    "pagina_sobre": """O {portal} é um portal de notícias dedicado à indústria, à tecnologia, à automação e aos negócios do Paraná, com o que acontece no Brasil e afeta o estado.

## O que você encontra aqui

**Chamadas de outros veículos.** Mostramos título, resumo curto e imagem, com o nome da fonte. Elas trazem uma seta ao lado do título, e a leitura completa acontece no site original.

**Matérias que abrem aqui.** São textos completos, produzidos e assinados pela redação do {portal}.

## Para quem escrevemos

Para quem trabalha na produção, na manutenção, na engenharia e na gestão de empresas industriais, e para quem quer entender como a tecnologia muda o trabalho e a economia.""",
    "pagina_expediente": """## Expediente

**Redação:** {portal}

## Política editorial

**Conteúdo próprio.** As matérias que abrem dentro do portal são autorais, escritas e revisadas pela redação do {portal}. Dados e pesquisas citados trazem a fonte no próprio texto. Quando uma matéria usa informações fornecidas pela empresa retratada, o texto avisa.

**Conteúdo de terceiros.** Nas chamadas de outros veículos exibimos apenas título, resumo curto, imagem e link. Os direitos pertencem aos veículos de origem. Se a sua publicação não deseja aparecer aqui, escreva pela página de contato.

**Correções.** Erros são corrigidos assim que confirmados. Avise pela página de contato e informe o endereço da matéria.""",
}

# (nome, slug)
CATEGORIAS = [
    ("Paraná", "parana"),
    ("Indústria 4.0", "industria-4-0"),
    ("Tecnologia & IA", "tecnologia-ia"),
    ("Economia", "economia"),
    ("Mercado de Trabalho", "mercado-de-trabalho"),
]


def _google(consulta):
    return f"https://news.google.com/rss/search?q={consulta}+when:7d&hl=pt-BR&gl=BR&ceid=BR:pt-419"


# (nome, url, slug da categoria, ativa)
FONTES = [
    ("Economia PR", "https://economiapr.com.br/feed/", "parana", 1),
    ("Agência Estadual de Notícias", "https://www.parana.pr.gov.br/rss.xml", "parana", 1),
    ("Tribuna do Paraná", "https://www.tribunapr.com.br/feed/", "parana", 1),
    ("RIC", "https://ric.com.br/feed/", "parana", 1),
    ("Google Notícias: indústria no Paraná", _google("industria+Paran%C3%A1+investimento"), "parana", 1),
    ("Bem Paraná", "https://www.bemparana.com.br/feed/", "parana", 0),
    ("G1 Paraná", "https://g1.globo.com/rss/g1/pr/parana/", "parana", 0),
    ("Google Notícias: indústria e automação", _google("industria+automacao+inteligencia+artificial"), "industria-4-0", 1),
    ("Google Notícias: manutenção preditiva e IoT", _google("%22manuten%C3%A7%C3%A3o+preditiva%22+OR+%22ind%C3%BAstria+4.0%22"), "industria-4-0", 1),
    ("Automação Industrial", "https://www.automacaoindustrial.info/feed/", "industria-4-0", 1),
    ("Google Notícias: tecnologia no Paraná",
     _google("(tecnologia+OR+startup+OR+inova%C3%A7%C3%A3o)+(Curitiba+OR+Londrina+OR+Maring%C3%A1+OR+Cascavel)"), "tecnologia-ia", 1),
    ("G1 Tecnologia", "https://g1.globo.com/rss/g1/tecnologia/", "tecnologia-ia", 1),
    ("Canaltech", "https://canaltech.com.br/rss/", "tecnologia-ia", 1),
    ("Olhar Digital", "https://olhardigital.com.br/feed/", "tecnologia-ia", 1),
    ("Convergência Digital", "https://www.convergenciadigital.com.br/feed/", "tecnologia-ia", 0),
    ("Google Notícias: economia do Paraná",
     _google("intitle:Paran%C3%A1+(economia+OR+exporta%C3%A7%C3%B5es+OR+cooperativa+OR+energia+OR+investimentos)"), "economia", 1),
    ("Agência Brasil Economia", "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml", "economia", 1),
    ("G1 Economia", "https://g1.globo.com/dynamo/economia/rss2.xml", "economia", 1),
    ("InfoMoney", "https://www.infomoney.com.br/feed/", "economia", 1),
    ("Google Notícias: emprego no Paraná", _google("(emprego+OR+vagas+OR+Senai)+(Paran%C3%A1+OR+Curitiba)"), "mercado-de-trabalho", 1),
    ("G1 Trabalho e Carreira", "https://g1.globo.com/rss/g1/trabalho-e-carreira/", "mercado-de-trabalho", 1),
    ("Google Notícias: emprego na indústria", _google("emprego+industria+qualificacao+senai"), "mercado-de-trabalho", 1),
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


def texto(chave):
    cfg = ler()
    return cfg[chave].replace("{portal}", cfg["nome"])


def termos(chave):
    """Lista separada por vírgulas, já normalizada para comparar com a coluna busca."""
    return [t for t in (normalizar(p) for p in ler()[chave].split(",")) if t]


def cor_valida(valor):
    return bool(re.fullmatch(r"#[0-9a-fA-F]{6}", valor or ""))


def _contraste(cor):
    """Preto ou branco, o que tiver melhor contraste sobre a cor (WCAG)."""
    canais = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, gr, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    luz = 0.2126 * r + 0.7152 * gr + 0.0722 * b
    return "#ffffff" if 1.05 / (luz + 0.05) >= (luz + 0.05) / 0.05 else "#10151f"


def tema(cfg):
    return {
        "primaria": cfg["cor_primaria"],
        "sobre_primaria": _contraste(cfg["cor_primaria"]),
        "destaque": cfg["cor_destaque"],
        "sobre_destaque": _contraste(cfg["cor_destaque"]),
        "topo": cfg["cor_topo"],
        "sobre_topo": _contraste(cfg["cor_topo"]),
    }
