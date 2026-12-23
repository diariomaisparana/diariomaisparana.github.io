"""Motor de agregação de notícias.

A capa sempre lê do banco. Quando o cache vence, a atualização roda em segundo
plano e o leitor não espera. Um feed com problema nunca derruba os demais.
"""
import calendar
import ipaddress
import logging
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import feedparser
import re
import requests
from bs4 import BeautifulSoup

from . import db
from .texto import agora_iso, encurtar, ha_iso, limpar_html, normalizar

log = logging.getLogger("portal.rss")

TEMPO_MAXIMO = 5          # segundos por feed, do início ao fim
BYTES_FEED = 6_000_000
BYTES_PAGINA = 400_000    # o suficiente para achar o og:image no <head>
ITENS_POR_FONTE = 30
PAGINAS_POR_RODADA = 60   # buscas de og:image por atualização
DIAS_GUARDADOS = 15
TRAVA_SEGUNDOS = 90
# Anúncio em formato de notícia, que alguns veículos incluem no feed
PUBLICIDADE = re.compile(r"/(publi|publieditorial|publieditoriais|especial-publicitario|patrocinado|conteudo-de-marca)/")
# G1 e ge misturam notícias de cidades no feed nacional. O endereço delas traz a sigla do estado: g1.globo.com/ma/...
REGIONAL = re.compile(r"//(g1|ge)\.globo\.com/[a-z]{2}/")
CABECALHOS = {
    "User-Agent": "Mozilla/5.0 (compatible; PortalRSS/1.0)",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class FalhaFeed(Exception):
    """Erro com mensagem pronta para o painel."""


# ---------- rede ----------

def _endereco_publico(url):
    """Impede que um feed aponte para a rede interna do servidor."""
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        return False
    try:
        enderecos = {info[4][0] for info in socket.getaddrinfo(partes.hostname, None)}
    except (OSError, UnicodeError):
        return False
    return all(ipaddress.ip_address(e.split("%")[0]).is_global for e in enderecos)


def baixar(url, max_bytes, cortar=False):
    """Baixa com prazo total, limite de tamanho e conferência a cada redirecionamento."""
    prazo = time.monotonic() + TEMPO_MAXIMO
    for _ in range(5):
        if not _endereco_publico(url):
            raise FalhaFeed("Endereço inválido ou inacessível")
        restante = prazo - time.monotonic()
        if restante <= 0:
            raise FalhaFeed(f"Sem resposta em {TEMPO_MAXIMO} s")
        with requests.get(url, headers=CABECALHOS, timeout=restante, stream=True,
                          allow_redirects=False) as resposta:
            if resposta.is_redirect:
                url = urljoin(url, resposta.headers["Location"])
                continue
            if resposta.status_code != 200:
                raise FalhaFeed(f"O servidor respondeu com código {resposta.status_code}")
            corpo = bytearray()
            for parte in resposta.iter_content(16_384):
                corpo += parte
                if len(corpo) >= max_bytes:
                    if cortar:
                        break
                    raise FalhaFeed("Feed grande demais")
                if time.monotonic() > prazo:
                    raise FalhaFeed(f"Sem resposta em {TEMPO_MAXIMO} s")
            return bytes(corpo)
    raise FalhaFeed("Redirecionamentos demais")


# ---------- leitura do feed ----------

def _url_imagem_bruta(valor):
    valor = (valor or "").strip()
    if valor.startswith("//"):
        valor = "https:" + valor
    # SVG em feed é sempre logotipo, nunca foto
    if not valor.startswith(("http://", "https://")) or urlsplit(valor).path.lower().endswith(".svg"):
        return None
    return valor


def _pixel(img):
    """Reconhece imagens de rastreamento, declaradas com largura 0 ou 1, e as que a Agência Brasil põe nos textos que cede."""
    if re.search(r"/ebc\.(png|gif)", str(img.get("src", ""))):
        return True
    estilo = str(img.get("style", "")).replace(" ", "")
    return str(img.get("width", "")) in ("0", "1") or "width:1px" in estilo or "width:0" in estilo


def _url_imagem(valor):
    """Alguns feeds WordPress mandam miniatura. O mesmo endereço aceita tamanho maior (fit=300,200)
    ou tem a foto original sem o sufixo de corte (-150x150)."""
    url = _url_imagem_bruta(valor)
    url = re.sub(r"(/wp-content/uploads/.+)-150x150(\.\w+)$", r"\1\2", url) if url else url
    return re.sub(r"([?&]fit=)[1-5]?\d{2}(?:%2C|,)\d+", r"\g<1>1200%2C1200", url) if url else url


def _imagem_do_item(item):
    destaque = _url_imagem(item.get("imagem-destaque"))  # campo próprio da Agência Brasil
    if destaque:
        return destaque
    for midia in item.get("media_content", []):
        tipo = midia.get("type", "") or midia.get("medium", "")
        if not tipo or tipo.startswith("image"):
            achada = _url_imagem(midia.get("url"))
            if achada:
                return achada
    for anexo in item.get("enclosures", []):
        if anexo.get("type", "image").startswith("image"):
            achada = _url_imagem(anexo.get("href"))
            if achada:
                return achada
    for miniatura in item.get("media_thumbnail", []):
        achada = _url_imagem(miniatura.get("url"))
        if achada:
            return achada
    blocos = [c.get("value", "") for c in item.get("content", [])] + [item.get("summary", "")]
    for html in blocos:
        if "<img" not in html:
            continue
        for img in BeautifulSoup(html, "html.parser").find_all("img"):
            achada = None if _pixel(img) else _url_imagem(img.get("src"))
            if achada:
                return achada
    return None


def _data_do_item(item):
    estrutura = item.get("published_parsed") or item.get("updated_parsed")
    if not estrutura:
        return agora_iso()
    momento = datetime.fromtimestamp(calendar.timegm(estrutura), timezone.utc)
    # Datas no futuro travariam a notícia no topo da capa
    return min(momento.strftime("%Y-%m-%dT%H:%M:%SZ"), agora_iso())


def _interpretar(conteudo, fonte):
    feed = feedparser.parse(conteudo)
    if not feed.entries:
        raise FalhaFeed("O endereço não trouxe nenhuma notícia em formato RSS")
    google = "news.google.com" in fonte["url"]
    noticias = []
    for item in sorted(feed.entries, key=_data_do_item, reverse=True)[:ITENS_POR_FONTE]:
        titulo = limpar_html(item.get("title"))
        link = (item.get("link") or "").strip()
        if not titulo or not link.startswith(("http://", "https://")) or PUBLICIDADE.search(link):
            continue
        if not fonte.get("estado_id") and REGIONAL.search(link):
            continue
        veiculo = fonte["nome"]
        resumo = limpar_html(item.get("summary"))
        if google:
            # No Google Notícias o veículo vem em <source> e repetido no fim do título,
            # e o "resumo" é só o título outra vez
            veiculo = (item.get("source") or {}).get("title") or "Google Notícias"
            if titulo.endswith(f" - {veiculo}"):
                titulo = titulo[: -len(veiculo) - 3].strip()
            resumo = ""
        if normalizar(resumo).startswith(normalizar(titulo)) and len(resumo) < len(titulo) + 40:
            resumo = ""
        chave = normalizar(titulo)
        if not chave:
            continue
        noticias.append({
            "veiculo": veiculo, "titulo": titulo, "titulo_chave": chave, "link": link,
            "resumo": encurtar(resumo), "imagem": _imagem_do_item(item),
            "imagem_buscada": 1 if google else 0,  # o link do Google não expõe og:image
            "publicada_em": _data_do_item(item), "busca": normalizar(f"{titulo} {resumo} {veiculo}"),
        })
    return noticias


def _coletar(fonte):
    """Retorna (fonte, notícias, erro). Nunca levanta exceção."""
    try:
        return fonte, _interpretar(baixar(fonte["url"], BYTES_FEED), fonte), None
    except FalhaFeed as falha:
        return fonte, [], str(falha)
    except requests.Timeout:
        return fonte, [], f"Sem resposta em {TEMPO_MAXIMO} s"
    except requests.RequestException:
        return fonte, [], "Não foi possível conectar"
    except Exception:
        log.exception("Falha inesperada em %s", fonte["nome"])
        return fonte, [], "Erro ao ler o feed"


def _buscar_og_image(link):
    try:
        sopa = BeautifulSoup(baixar(link, BYTES_PAGINA, cortar=True), "html.parser")
        for atributo, nome in (("property", "og:image"), ("name", "twitter:image")):
            meta = sopa.find("meta", attrs={atributo: nome})
            if meta and _url_imagem(meta.get("content")):
                return _url_imagem(meta["content"])
    except Exception as erro:
        log.debug("Sem og:image em %s: %s", link, erro)
    return None


# ---------- gravação ----------

def _travar(con):
    """Trava no banco: vale também entre processos do Gunicorn."""
    con.execute("INSERT OR IGNORE INTO configuracoes (chave, valor) VALUES ('_rss_trava', '')")
    obteve = con.execute("UPDATE configuracoes SET valor = ? WHERE chave = '_rss_trava' AND valor < ?",
                         (agora_iso(), ha_iso(seconds=TRAVA_SEGUNDOS))).rowcount == 1
    con.commit()
    return obteve


def atualizar(caminho_banco):
    """Atualiza todas as fontes ativas. Retorna um resumo ou None se já houver outra em andamento."""
    with db.conexao_avulsa(caminho_banco) as con:
        if not _travar(con):
            return None
        try:
            fontes = [dict(f) for f in con.execute("SELECT * FROM fontes WHERE ativa = 1")]
            novas, erros = 0, []
            with ThreadPoolExecutor(max_workers=8) as grupo:
                for fonte, noticias, erro in grupo.map(_coletar, fontes):
                    if erro:
                        erros.append(f"{fonte['nome']}: {erro}")
                        con.execute("UPDATE fontes SET erro = ? WHERE id = ?", (erro, fonte["id"]))
                    else:
                        for n in noticias:
                            # UNIQUE em link e título descarta repetidas
                            novas += con.execute(
                                "INSERT OR IGNORE INTO noticias (fonte_id, veiculo, titulo, titulo_chave, link, "
                                "resumo, imagem, imagem_buscada, publicada_em, busca) VALUES (:fonte_id, :veiculo, "
                                ":titulo, :titulo_chave, :link, :resumo, :imagem, :imagem_buscada, :publicada_em, :busca)",
                                {**n, "fonte_id": fonte["id"]}).rowcount
                        con.execute("UPDATE fontes SET erro = NULL, atualizada_em = ? WHERE id = ?",
                                    (agora_iso(), fonte["id"]))
                    con.commit()

            con.execute("DELETE FROM noticias WHERE publicada_em < ?", (ha_iso(days=DIAS_GUARDADOS),))
            con.execute("INSERT OR REPLACE INTO configuracoes (chave, valor) VALUES ('_rss_atualizado', ?)",
                        (agora_iso(),))
            con.commit()

            sem_imagem = con.execute(
                "SELECT id, link FROM noticias WHERE imagem IS NULL AND imagem_buscada = 0 "
                "ORDER BY publicada_em DESC LIMIT ?", (PAGINAS_POR_RODADA,)).fetchall()
            with ThreadPoolExecutor(max_workers=8) as grupo:
                for linha, imagem in zip(sem_imagem, grupo.map(_buscar_og_image, [s["link"] for s in sem_imagem])):
                    con.execute("UPDATE noticias SET imagem = ?, imagem_buscada = 1 WHERE id = ?",
                                (imagem, linha["id"]))
            con.commit()
            log.info("Feeds atualizados: %s fontes, %s notícias novas, %s com erro", len(fontes), novas, len(erros))
            return {"fontes": len(fontes), "novas": novas, "erros": erros}
        finally:
            con.execute("UPDATE configuracoes SET valor = '' WHERE chave = '_rss_trava'")
            con.commit()


def _em_segundo_plano(caminho_banco):
    try:
        atualizar(caminho_banco)
    except Exception:
        log.exception("A atualização dos feeds falhou")


def atualizar_se_vencido(app, cfg):
    """Dispara a atualização em segundo plano quando o cache passou do TTL."""
    ttl = max(5, int(cfg["cache_ttl_minutos"]))
    if cfg.get("_rss_atualizado", "") > ha_iso(minutes=ttl) or cfg.get("_rss_trava", "") > ha_iso(seconds=TRAVA_SEGUNDOS):
        return
    threading.Thread(target=_em_segundo_plano, args=(app.config["DATABASE_PATH"],), daemon=True).start()
