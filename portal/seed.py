"""Carga inicial: roda uma única vez, com o banco vazio.

As matérias ficam em portal/conteudo_inicial/*.md, com campos no topo e o
texto em Markdown depois da linha ---.
"""
from pathlib import Path

from flask import current_app

from . import conteudo, db, whitelabel
from .texto import agora_iso, ha_iso, slugificar

PASTA = Path(__file__).parent / "conteudo_inicial"


def _ler_materia(arquivo):
    topo, corpo = arquivo.read_text(encoding="utf-8").split("\n---\n", 1)
    campos = dict(linha.split(": ", 1) for linha in topo.strip().splitlines())
    return campos, corpo.strip()


def popular():
    if db.um("SELECT 1 FROM configuracoes WHERE chave = '_seed'"):
        return
    whitelabel.salvar({**whitelabel.PADRAO, "cache_ttl_minutos": str(current_app.config["CACHE_TTL_MINUTES"])})

    for ordem, (nome, slug) in enumerate(whitelabel.CATEGORIAS, 1):
        db.executar("INSERT OR IGNORE INTO categorias (nome, slug, ordem) VALUES (?, ?, ?)", nome, slug, ordem * 10)
    ids = {c["slug"]: c["id"] for c in whitelabel.categorias()}

    for nome, url, categoria, ativa in whitelabel.FONTES:
        db.executar("INSERT OR IGNORE INTO fontes (nome, url, categoria_id, ativa) VALUES (?, ?, ?, ?)",
                    nome, url, ids.get(categoria), ativa)

    autor = "Redação"
    for arquivo in sorted(PASTA.glob("*.md")):
        c, corpo = _ler_materia(arquivo)
        db.executar(
            "INSERT OR IGNORE INTO artigos (slug, titulo, linha_fina, autor, categoria_id, corpo, imagem, imagem_legenda, "
            "publicado, destaque, publicado_em, atualizado_em, busca) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)",
            slugificar(c["titulo"]), c["titulo"], c["linha_fina"], autor, ids.get(c["categoria"]), corpo,
            c["imagem"], c.get("legenda", ""), int(c["destaque"]), ha_iso(hours=int(c["horas_atras"])), agora_iso(),
            conteudo.texto_busca(c["titulo"], c["linha_fina"], corpo, autor))
    whitelabel.salvar({"_seed": agora_iso()})
