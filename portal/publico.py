"""Páginas abertas ao leitor."""
import re

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, send_from_directory, url_for)

from . import conteudo, db, seguranca, whitelabel
from .idioma import t
from .rss import atualizar_se_vencido
from .texto import agora_iso, minutos_leitura

bp = Blueprint("publico", __name__)
POR_PAGINA = 24
PROPRIAS_POR_PAGINA = 6


@bp.before_request
def manter_cache():
    if not current_app.config["ESTATICO"] and request.endpoint in ("publico.capa", "publico.categoria", "publico.giro"):
        atualizar_se_vencido(current_app._get_current_object(), whitelabel.ler())


@bp.get("/")
def capa():
    usadas = {}
    recentes = conteudo.priorizar(conteudo.noticias(240))
    manchete = conteudo.artigo_destaque() or next(iter(conteudo.escolher(recentes, 1, usadas, so_com_imagem=True)), None)
    proprias = conteudo.artigos(limite=12, exceto=manchete["id"] if manchete and "slug" in manchete.keys() else 0)
    ultimas = conteudo.escolher(recentes, 6, usadas)
    giro = conteudo.misturar(conteudo.escolher(recentes, 8 - len(proprias[:2]), usadas, so_com_imagem=True), proprias[:2])
    blocos, restantes = [], proprias[2:]
    for cat in whitelabel.categorias():
        candidatas = conteudo.priorizar(conteudo.noticias(90, categoria_id=cat["id"]))
        principal = [a for a in restantes if a["categoria_id"] == cat["id"]][:1] or \
            conteudo.escolher(candidatas, 1, usadas, so_com_imagem=True) or \
            conteudo.escolher(candidatas, 1, usadas)
        lista = conteudo.escolher(candidatas, 6, usadas)
        if principal:
            blocos.append({"categoria": cat, "principal": principal[0], "lista": lista})
    return render_template("capa.html", manchete=manchete, ultimas=ultimas, giro=giro, blocos=blocos)


def _lista(titulo, ativo, categoria_id=None):
    """Página de chamadas externas com as matérias do portal distribuídas entre elas."""
    pagina = max(1, request.args.get("pagina", 1, type=int))
    externas = conteudo.noticias(POR_PAGINA + 1, (pagina - 1) * POR_PAGINA, categoria_id)
    proprias = conteudo.artigos(PROPRIAS_POR_PAGINA + 1, categoria_id, pular=(pagina - 1) * PROPRIAS_POR_PAGINA)
    tem_mais = len(externas) > POR_PAGINA or len(proprias) > PROPRIAS_POR_PAGINA
    if current_app.config["ESTATICO"]:
        tem_mais = tem_mais and pagina < current_app.config["ESTATICO"]
    return render_template("lista.html", titulo=titulo, ativo=ativo, pagina=pagina,
                           chamadas=conteudo.misturar(externas[:POR_PAGINA], proprias[:PROPRIAS_POR_PAGINA]),
                           tem_mais=tem_mais)


@bp.get("/giro")
def giro():
    return _lista(t("Giro de Notícias"), "giro")


@bp.get("/categoria/<slug>")
def categoria(slug):
    cat = db.um("SELECT * FROM categorias WHERE slug = ?", slug)
    if not cat:
        abort(404)
    return _lista(cat["nome"], slug, cat["id"])


@bp.get("/artigo/<slug>")
def artigo(slug):
    materia = conteudo.artigo_por_slug(slug)
    # Rascunhos só abrem para quem está logado no painel
    if not materia or not (materia["publicado"] or seguranca.logado()):
        abort(404)
    return render_template("artigo.html", a=materia, minutos=minutos_leitura(materia["corpo"]),
                           relacionados=conteudo.leia_tambem(materia),
                           endereco=url_for("publico.artigo", slug=slug, _external=True))


@bp.get("/busca")
def busca():
    consulta = " ".join(request.args.get("q", "").split())[:100]
    return render_template("busca.html", consulta=consulta, chamadas=conteudo.buscar(consulta))


@bp.get("/sobre")
def sobre():
    return render_template("pagina.html", titulo=t("Sobre o portal"), corpo=whitelabel.texto("pagina_sobre"))


@bp.get("/expediente")
def expediente():
    return render_template("pagina.html", titulo=t("Expediente e política editorial"),
                           corpo=whitelabel.texto("pagina_expediente"))


@bp.route("/contato", methods=["GET", "POST"])
def contato():
    dados, erros = {}, {}
    if request.method == "POST":
        dados = {c: request.form.get(c, "").strip() for c in ("nome", "email", "assunto", "mensagem")}
        if request.form.get("site"):  # campo invisível: só robôs preenchem
            return redirect(url_for("publico.contato"))
        if not 2 <= len(dados["nome"]) <= 120:
            erros["nome"] = t("Informe seu nome.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", dados["email"]) or len(dados["email"]) > 200:
            erros["email"] = t("Informe um e-mail válido, como nome@empresa.com.br.")
        if not 3 <= len(dados["assunto"]) <= 160:
            erros["assunto"] = t("Resuma o assunto em até 160 caracteres.")
        if not 20 <= len(dados["mensagem"]) <= 5000:
            erros["mensagem"] = t("Escreva entre 20 e 5.000 caracteres.")
        if not erros:
            db.executar("INSERT INTO pautas (nome, email, assunto, mensagem, recebida_em) VALUES (?, ?, ?, ?, ?)",
                        dados["nome"], dados["email"], dados["assunto"], dados["mensagem"], agora_iso())
            flash(t("Mensagem enviada. A redação vai ler e responder pelo e-mail informado, se for o caso."))
            return redirect(url_for("publico.contato"))
    return render_template("contato.html", dados=dados, erros=erros), 400 if erros else 200


@bp.get("/giro/status")
def status_giro():
    """A capa consulta este endereço na primeira execução, enquanto o cache está vazio."""
    return jsonify(pronto=db.um("SELECT 1 FROM noticias LIMIT 1") is not None)


@bp.get("/midia/<path:arquivo>")
def midia(arquivo):
    return send_from_directory(current_app.config["UPLOAD_DIR"], arquivo, max_age=86400 * 30)
