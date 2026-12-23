"""Espaços de publicidade.

São no máximo dois por página, com altura reservada para o texto não pular, sem
janelas, vídeos ou anúncios que seguem a rolagem. A ordem de preferência é:

1. anúncio vendido pelo portal e cadastrado no painel (aparece em qualquer página);
2. Google AdSense, só dentro de matérias próprias, porque as regras do Google
   não aceitam anúncios em páginas feitas de chamadas de outros sites;
3. convite discreto para anunciar, se já houver canal de contato configurado.

Sem nenhum dos três, o espaço some da página.
"""
import re
import time
from datetime import datetime

from flask import g

from . import db, whitelabel
from .texto import FUSO

CLIENTE = re.compile(r"ca-pub-\d{16}")
BLOCO = re.compile(r"\d{6,12}")


def adsense():
    """Código de editor do AdSense, se estiver configurado."""
    cliente = whitelabel.ler()["adsense_cliente"]
    return cliente if CLIENTE.fullmatch(cliente) else ""


def ads_txt():
    """Arquivo que autoriza o Google a vender anúncios neste domínio."""
    return f"google.com, {adsense()[3:]}, DIRECT, f08c47fec0942fa0\n" if adsense() else ""


def vigentes():
    onde = g.estado["slug"] if g.get("estado") else "brasil"
    hoje = datetime.now(FUSO).date().isoformat()
    return db.todos("SELECT * FROM anuncios WHERE ativo = 1 AND onde IN ('', ?) AND (inicio = '' OR inicio <= ?) "
                    "AND (fim = '' OR fim >= ?) ORDER BY id", onde, hoje, hoje)


def espaco(numero, materia=False):
    """O que mostrar no espaço 1 ou 2 da página. Com mais anunciantes do que espaços, há rodízio de hora em hora."""
    anuncios = vigentes()
    if len(anuncios) >= numero:
        vez = int(time.time() // 3600) + numero - 1
        return {"tipo": "banner", "a": anuncios[vez % len(anuncios)]}
    bloco = whitelabel.ler()[f"adsense_bloco_{numero}"]
    if materia and adsense() and BLOCO.fullmatch(bloco):
        return {"tipo": "adsense", "cliente": adsense(), "bloco": bloco}
    if numero == 1 and whitelabel.canal_aberto():
        return {"tipo": "convite"}
    return None


def dividir(html):
    """Parte o texto antes de um intertítulo, com pelo menos três parágrafos de cada lado."""
    for corte in re.finditer(r"<h2>", html):
        antes, depois = html[:corte.start()], html[corte.start():]
        if antes.count("</p>") >= 3 and depois.count("</p>") >= 3:
            return antes, depois
    return html, ""
