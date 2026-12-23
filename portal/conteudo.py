"""Consultas de notícias externas e artigos internos."""
import re

from flask import g

from . import db, whitelabel
from .texto import ha_iso, normalizar

_NOTICIAS = """
SELECT n.*, c.nome AS categoria, c.slug AS categoria_slug, e.nome AS estado
FROM noticias n JOIN fontes f ON f.id = n.fonte_id AND f.ativa = 1
LEFT JOIN categorias c ON c.id = f.categoria_id
LEFT JOIN estados e ON e.id = f.estado_id
"""
_ARTIGOS = """
SELECT a.*, c.nome AS categoria, c.slug AS categoria_slug, e.nome AS estado, e.slug AS estado_slug, e.marca AS estado_marca
FROM artigos a LEFT JOIN categorias c ON c.id = a.categoria_id
LEFT JOIN estados e ON e.id = a.estado_id
"""


def _permitidas():
    """Condição SQL que esconde os termos bloqueados no painel. Compara palavras inteiras.
    A leitura das chamadas acontece uma vez por página, e não uma vez por bloco."""
    if "bloqueadas" not in g:
        termos = whitelabel.termos("termos_bloqueados")
        padrao = re.compile(rf"\b(?:{'|'.join(termos)})\b") if termos else None
        g.bloqueadas = [n["id"] for n in db.todos("SELECT id, busca FROM noticias") if padrao and padrao.search(n["busca"])]
    return f"n.id NOT IN ({', '.join(map(str, g.bloqueadas))})"


def noticias(limite, pular=0, categoria_id=None, estado_id=None, todas=False, desde=""):
    """Sem estado, vêm só as fontes nacionais. Com todas=True, vem a rede inteira."""
    filtro, params = _permitidas(), []
    if not todas:
        filtro, params = f"{filtro} AND f.estado_id IS ?", [*params, estado_id]
    if desde:
        filtro, params = f"{filtro} AND n.publicada_em >= ?", [*params, desde]
    if categoria_id:
        filtro, params = f"{filtro} AND f.categoria_id = ?", [*params, categoria_id]
    return db.todos(f"{_NOTICIAS} WHERE {filtro} ORDER BY n.publicada_em DESC, n.id LIMIT ? OFFSET ?", *params, limite, pular)


def do_dia(limite, **filtros):
    """Chamadas das últimas 36 horas. Se houver poucas, como em feriados, vale o que existir."""
    recentes = noticias(limite, desde=ha_iso(hours=36), **filtros)
    return recentes if len(recentes) >= 30 else noticias(limite, **filtros)


def artigos(limite=-1, categoria_id=None, exceto=0, pular=0, estado_id=None):
    filtro, params = "", []
    if categoria_id:
        filtro, params = "AND a.categoria_id = ?", [categoria_id]
    if estado_id:
        filtro, params = f"{filtro} AND a.estado_id = ?", [*params, estado_id]
    return db.todos(f"{_ARTIGOS} WHERE a.publicado = 1 AND a.id != ? {filtro} "
                    "ORDER BY a.publicado_em DESC, a.id LIMIT ? OFFSET ?", exceto, *params, limite, pular)


def misturar(externas, proprias, intervalo=4):
    """Distribui as matérias do portal entre as chamadas externas, uma a cada intervalo."""
    lista = list(externas)
    for i, materia in enumerate(proprias):
        lista.insert(1 + i * intervalo, materia)
    return lista


def artigo_por_slug(slug):
    return db.um(f"{_ARTIGOS} WHERE a.slug = ?", slug)


def artigo_destaque(estado_id=None):
    """Matéria marcada como manchete no painel. Sem marcação, a página abre com uma chamada do fluxo."""
    filtro, params = ("AND a.estado_id = ?", [estado_id]) if estado_id else ("", [])
    return db.um(f"{_ARTIGOS} WHERE a.publicado = 1 AND a.destaque = 1 {filtro} LIMIT 1", *params)


def leia_tambem(artigo, quantidade=3):
    """Mesma categoria primeiro, depois os mais recentes."""
    outros = artigos(exceto=artigo["id"])
    return sorted(outros, key=lambda a: a["categoria_id"] != artigo["categoria_id"])[:quantidade]


def buscar(consulta, limite=60):
    termos = normalizar(consulta).split()[:8]
    if not termos:
        return []
    # normalizar() só deixa letras, números e espaço, então não há curingas de LIKE a escapar
    params = [f"%{t}%" for t in termos]
    filtro = lambda alias: " AND ".join([f"{alias}.busca LIKE ?"] * len(termos))
    internos = db.todos(f"{_ARTIGOS} WHERE a.publicado = 1 AND {filtro('a')} ORDER BY a.publicado_em DESC", *params)
    externos = db.todos(f"{_NOTICIAS} WHERE {filtro('n')} AND {_permitidas()} ORDER BY n.publicada_em DESC LIMIT ?",
                        *params, limite)
    return misturar(externos, internos)


def priorizar(lista, uf=None):
    """Assuntos do portal primeiro. Na página de um estado, vale mais citar o estado. Também sobe o fato
    que vários veículos noticiaram. A ordem por data vale dentro de cada grupo."""
    temas = [f" {t} " for t in whitelabel.termos("termos_prioritarios")]
    locais = [f" {t} " for t in (whitelabel.separar(uf["termos"]) if uf else whitelabel.termos("termos_locais"))]
    peso_tema, peso_local = (1, 2) if uf else (2, 1)
    titulos = [(n["veiculo"].split()[0], _palavras(n)) for n in lista]

    def repercussao(n):
        """Quantos outros veículos deram a mesma notícia, até dois. G1 e G1 Economia contam como um só."""
        palavras, veiculo = _palavras(n), n["veiculo"].split()[0]
        return min(2, len({v for v, outras in titulos if v != veiculo and _mesmo_fato(palavras, outras)}))

    def peso(n):
        texto = f" {n['busca']} "
        return (-peso_tema * any(t in texto for t in temas) - peso_local * any(t in texto for t in locais)
                - 2 * repercussao(n))
    return sorted(lista, key=peso)


def _palavras(n):
    return {p for p in n["titulo_chave"].split() if len(p) > 3}


def _mesmo_fato(palavras, outras):
    """Dois veículos contando a mesma história: a maior parte das palavras do título menor está no outro."""
    menor = min(len(palavras), len(outras))
    return menor >= 3 and len(palavras & outras) / menor >= 0.6


def escolher(candidatas, quantidade, usadas, por_veiculo=2, so_com_imagem=False):
    """Escolhe notícias sem repetir assunto na página e sem deixar um veículo dominar o bloco.
    usadas guarda o que já saiu na página: {id: palavras do título}."""
    escolhidas, contagem = [], {}
    for n in candidatas:
        if len(escolhidas) == quantidade:
            break
        if n["id"] in usadas or (so_com_imagem and not n["imagem"]):
            continue
        if contagem.get(n["veiculo"], 0) >= por_veiculo:
            continue
        palavras = _palavras(n)
        if any(_mesmo_fato(palavras, outras) for outras in usadas.values()):
            continue
        contagem[n["veiculo"]] = contagem.get(n["veiculo"], 0) + 1
        usadas[n["id"]] = palavras
        escolhidas.append(n)
    return escolhidas


def texto_busca(titulo, linha_fina, corpo, autor, veiculo=""):
    return normalizar(f"{titulo} {linha_fina} {autor} {veiculo} {corpo}")
