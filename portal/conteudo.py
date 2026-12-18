"""Consultas de notícias externas e artigos internos."""
from . import db, whitelabel
from .texto import normalizar

_NOTICIAS = """
SELECT n.*, c.nome AS categoria, c.slug AS categoria_slug
FROM noticias n JOIN fontes f ON f.id = n.fonte_id AND f.ativa = 1
LEFT JOIN categorias c ON c.id = f.categoria_id
"""
_ARTIGOS = """
SELECT a.*, c.nome AS categoria, c.slug AS categoria_slug
FROM artigos a LEFT JOIN categorias c ON c.id = a.categoria_id
"""


def _permitidas():
    """Condição SQL que esconde os termos bloqueados no painel. Compara palavras inteiras."""
    termos = whitelabel.termos("termos_bloqueados")
    condicao = " AND ".join(["' ' || n.busca || ' ' NOT LIKE ?"] * len(termos)) or "1 = 1"
    return condicao, [f"% {t} %" for t in termos]


def noticias(limite, pular=0, categoria_id=None):
    filtro, params = _permitidas()
    if categoria_id:
        filtro, params = f"{filtro} AND f.categoria_id = ?", [*params, categoria_id]
    return db.todos(f"{_NOTICIAS} WHERE {filtro} ORDER BY n.publicada_em DESC, n.id LIMIT ? OFFSET ?", *params, limite, pular)


def artigos(limite=-1, categoria_id=None, exceto=0, pular=0):
    filtro, params = "", []
    if categoria_id:
        filtro, params = "AND a.categoria_id = ?", [categoria_id]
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


def artigo_destaque():
    """Matéria marcada como manchete no painel. Sem marcação, a capa abre com uma chamada do fluxo."""
    return db.um(f"{_ARTIGOS} WHERE a.publicado = 1 AND a.destaque = 1 LIMIT 1")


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
    permitidas, bloqueios = _permitidas()
    externos = db.todos(f"{_NOTICIAS} WHERE {filtro('n')} AND {permitidas} ORDER BY n.publicada_em DESC LIMIT ?",
                        *params, *bloqueios, limite)
    return misturar(externos, internos)


def priorizar(lista):
    """Assuntos do portal primeiro e, entre eles, os que citam o estado. A ordem por data vale dentro de cada grupo."""
    temas, locais = ([f" {t} " for t in whitelabel.termos(c)] for c in ("termos_prioritarios", "termos_locais"))

    def peso(n):
        texto = f" {n['busca']} "
        return -2 * any(t in texto for t in temas) - any(t in texto for t in locais)
    return sorted(lista, key=peso)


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
        palavras = {p for p in n["titulo_chave"].split() if len(p) > 3}
        if any(_mesmo_fato(palavras, outras) for outras in usadas.values()):
            continue
        contagem[n["veiculo"]] = contagem.get(n["veiculo"], 0) + 1
        usadas[n["id"]] = palavras
        escolhidas.append(n)
    return escolhidas


def texto_busca(titulo, linha_fina, corpo, autor, veiculo=""):
    return normalizar(f"{titulo} {linha_fina} {autor} {veiculo} {corpo}")
