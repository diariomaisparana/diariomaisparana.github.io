"""Funções de texto e data usadas em todo o portal."""
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import markdown as md
import nh3
from bs4 import BeautifulSoup

FUSO = ZoneInfo("America/Sao_Paulo")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro")
DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

TAGS = {"p", "br", "hr", "h2", "h3", "h4", "strong", "em", "a", "ul", "ol", "li", "blockquote",
        "code", "pre", "img", "figure", "figcaption", "table", "thead", "tbody", "tr", "th", "td"}


def agora_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ha_iso(**intervalo):
    return (datetime.now(timezone.utc) - timedelta(**intervalo)).strftime("%Y-%m-%dT%H:%M:%SZ")


def ler_iso(valor):
    return datetime.strptime(valor, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def normalizar(texto):
    """Minúsculas, sem acentos nem pontuação. Base da busca e da deduplicação."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


def slugificar(texto):
    return normalizar(texto).replace(" ", "-")[:90].strip("-")


def _arrumar(texto):
    texto = " ".join(texto.split())
    # Assinatura que o WordPress acrescenta ao resumo dos feeds
    texto = re.sub(r"\s*(O post|The post) .{0,300}(apareceu primeiro em|appeared first on|first appeared on) .*$", "", texto)
    return texto.replace("R$ ", "R$\u00a0")


def limpar_html(html):
    if not html:
        return ""
    if "<" not in html and "&" not in html:
        return _arrumar(html)
    sopa = BeautifulSoup(html, "html.parser")
    for tag in sopa(["script", "style", "figure", "figcaption"]):
        tag.decompose()
    return _arrumar(sopa.get_text(" "))


def encurtar(texto, limite=180):
    if len(texto) <= limite:
        return texto
    return texto[:limite].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def markdown_seguro(texto):
    html = md.markdown(texto or "", extensions=["extra", "sane_lists", "smarty"],
                       extension_configs={"smarty": {"smart_dashes": False, "smart_ellipses": False}})
    # O h1 da página é o título da matéria
    html = html.replace("<h1>", "<h2>").replace("</h1>", "</h2>")
    return nh3.clean(html, tags=TAGS, link_rel="noopener noreferrer",
                     url_schemes={"http", "https", "mailto"})


def minutos_leitura(texto):
    return max(1, round(len(re.findall(r"\w+", texto or "")) / 200))


def tempo_relativo(valor, idioma="pt"):
    if not valor:
        return ""
    momento = ler_iso(valor)
    minutos = int((datetime.now(timezone.utc) - momento).total_seconds() // 60)
    if minutos < 1:
        return "now" if idioma == "en" else "agora"
    if minutos < 60:
        return f"{minutos} min ago" if idioma == "en" else f"há {minutos} min"
    if minutos < 60 * 24:
        return f"{minutos // 60} h ago" if idioma == "en" else f"há {minutos // 60} h"
    if minutos < 60 * 48:
        return "yesterday" if idioma == "en" else "ontem"
    return data_curta(valor, idioma)


def data_curta(valor, idioma="pt"):
    if not valor:
        return ""
    local = ler_iso(valor).astimezone(FUSO)
    if idioma == "en":
        return f"{MONTHS[local.month - 1][:3]} {local.day}, {local.year}"
    return f"{local.day} {MESES[local.month - 1][:3]}. {local.year}"


def data_extensa(valor, idioma="pt"):
    """Aceita texto ISO do banco (data e hora) ou datetime (dia da semana e data)."""
    if not valor:
        return ""
    if isinstance(valor, datetime):
        if idioma == "en":
            return f"{DAYS[valor.weekday()]}, {MONTHS[valor.month - 1]} {valor.day}, {valor.year}"
        return f"{DIAS[valor.weekday()]}, {valor.day} de {MESES[valor.month - 1]} de {valor.year}"
    local = ler_iso(valor).astimezone(FUSO)
    if idioma == "en":
        hora = f"{local.hour % 12 or 12}:{local:%M} {'a.m.' if local.hour < 12 else 'p.m.'}"
        return f"{MONTHS[local.month - 1]} {local.day}, {local.year}, {hora}"
    return f"{local.day} de {MESES[local.month - 1]} de {local.year}, {local:%Hh%M}"
