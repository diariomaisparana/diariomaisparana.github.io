"""Páginas abertas ao leitor."""
import re

from flask import (Blueprint, Response, abort, current_app, flash, g, jsonify, redirect,
                   render_template, request, send_from_directory, url_for)

from . import conteudo, db, publicidade, seguranca, whitelabel
from .idioma import t
from .rss import atualizar_se_vencido
from .texto import agora_iso, markdown_seguro, minutos_leitura

bp = Blueprint("publico", __name__)
POR_PAGINA = 24
PROPRIAS_POR_PAGINA = 6


@bp.before_request
def manter_cache():
    if not current_app.config["ESTATICO"] and request.endpoint in (
            "publico.capa", "publico.estado", "publico.categoria", "publico.giro", "publico.noticias"):
        atualizar_se_vencido(current_app._get_current_object(), whitelabel.ler())


def _abertura(uf=None):
    """Manchete, últimas e giro: a mesma abertura na capa do país e na página de cada estado."""
    estado_id = uf["id"] if uf else None
    usadas = {}
    recentes = conteudo.priorizar(conteudo.do_dia(240, estado_id=estado_id), uf)
    manchete = conteudo.artigo_destaque(estado_id) or next(
        iter(conteudo.escolher(recentes, 1, usadas, so_com_imagem=True)), None)
    proprias = conteudo.artigos(limite=12, estado_id=estado_id,
                                exceto=manchete["id"] if manchete and "slug" in manchete.keys() else 0)
    ultimas = sorted(conteudo.escolher(recentes, 6, usadas), key=lambda n: n["publicada_em"], reverse=True)
    no_giro = 2 if not uf else 1
    giro = conteudo.misturar(conteudo.escolher(recentes, 8 - len(proprias[:no_giro]), usadas, so_com_imagem=True),
                             proprias[:no_giro])
    return {"manchete": manchete, "ultimas": ultimas, "giro": giro}, recentes, proprias[no_giro:], usadas


@bp.get("/")
def capa():
    pagina, _, restantes, usadas = _abertura()
    estados = []
    for uf in whitelabel.estados():
        candidatas = conteudo.priorizar(conteudo.do_dia(90, estado_id=uf["id"]), uf)
        principal = conteudo.escolher(candidatas, 1, usadas, so_com_imagem=True)
        if principal:
            estados.append({"uf": uf, "cor": whitelabel.tema(whitelabel.ler(), uf)["primaria"], "principal": principal[0],
                            "lista": conteudo.escolher(candidatas, 2, usadas, por_veiculo=1)})
    blocos = []
    for cat in whitelabel.categorias():
        candidatas = conteudo.priorizar(conteudo.noticias(90, categoria_id=cat["id"]))
        principal = [a for a in restantes if a["categoria_id"] == cat["id"]][:1] or \
            conteudo.escolher(candidatas, 1, usadas, so_com_imagem=True) or \
            conteudo.escolher(candidatas, 1, usadas)
        lista = conteudo.escolher(candidatas, 6, usadas)
        if principal:
            blocos.append({"categoria": cat, "principal": principal[0], "lista": lista})
    return render_template("capa.html", **pagina, estados=estados, blocos=blocos)


def _uf(slug):
    """Define o estado da página. O logotipo, as cores e os anúncios saem daqui."""
    g.estado = db.um("SELECT * FROM estados WHERE slug = ?", slug)
    return g.estado or abort(404)


@bp.get("/<slug>")
def estado(slug):
    uf = _uf(slug)
    pagina, recentes, restantes, usadas = _abertura(uf)
    mais = conteudo.misturar(conteudo.escolher(recentes, 12, usadas, por_veiculo=3), restantes[:2])
    return render_template("capa.html", **pagina, mais=mais)


def _lista(titulo, ativo, categoria_id=None, estado_id=None):
    """Página de chamadas externas com as matérias do portal distribuídas entre elas."""
    pagina = max(1, request.args.get("pagina", 1, type=int))
    externas = conteudo.noticias(POR_PAGINA + 1, (pagina - 1) * POR_PAGINA, categoria_id, estado_id)
    proprias = conteudo.artigos(PROPRIAS_POR_PAGINA + 1, categoria_id, pular=(pagina - 1) * PROPRIAS_POR_PAGINA,
                                estado_id=estado_id)
    tem_mais = len(externas) > POR_PAGINA or len(proprias) > PROPRIAS_POR_PAGINA
    if current_app.config["ESTATICO"]:
        tem_mais = tem_mais and pagina < current_app.config["ESTATICO"]
    return render_template("lista.html", titulo=titulo, ativo=ativo, pagina=pagina,
                           chamadas=conteudo.misturar(externas[:POR_PAGINA], proprias[:PROPRIAS_POR_PAGINA]),
                           tem_mais=tem_mais)


@bp.get("/giro")
def giro():
    return _lista(t("Giro de Notícias"), "giro")


@bp.get("/noticias/<slug>")
def noticias(slug):
    uf = _uf(slug)
    return _lista(uf["titulo"], slug, estado_id=uf["id"])


@bp.get("/categoria/<slug>")
def categoria(slug):
    cat = db.um("SELECT * FROM categorias WHERE slug = ?", slug)
    if not cat:
        if request.path in whitelabel.MUDARAM:
            return redirect(whitelabel.MUDARAM[request.path], 301)
        abort(404)
    return _lista(cat["nome"], slug, cat["id"])


@bp.get("/artigo/<slug>")
def artigo(slug):
    materia = conteudo.artigo_por_slug(slug)
    # Rascunhos só abrem para quem está logado no painel
    if not materia or not (materia["publicado"] or seguranca.logado()):
        abort(404)
    if materia["estado_slug"]:
        _uf(materia["estado_slug"])
    return render_template("artigo.html", a=materia, minutos=minutos_leitura(materia["corpo"]),
                           partes=publicidade.dividir(markdown_seguro(materia["corpo"])),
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


@bp.get("/privacidade")
def privacidade():
    return render_template("pagina.html", titulo=t("Política de privacidade"), privacidade=True,
                           corpo=whitelabel.texto("pagina_privacidade"))


@bp.get("/ads.txt")
def ads_txt():
    return Response(publicidade.ads_txt() or abort(404), mimetype="text/plain")


@bp.get("/contato")
def contato():
    return redirect(url_for("publico.participe"), 301)


ASSUNTOS = ("Sugestão de pauta", "Correção de matéria", "Outro assunto")
FORMATOS = ("Banner", "Conteúdo patrocinado", "Ainda não sei")


@bp.route("/participe", methods=["GET", "POST"])
def participe():
    """Sugestão de pauta e pedido de anúncio. Na versão publicada, o envio sai do navegador do leitor (ver site.js)."""
    dados, erros = {}, {}
    tipo = "anuncio" if request.form.get("tipo") == "anuncio" else "pauta"
    if request.method == "POST":
        dados = {c: request.form.get(c, "").strip() for c in ("nome", "email", "telefone", "empresa", "onde", "assunto", "mensagem")}
        if request.form.get("botcheck"):  # campo invisível: só robôs preenchem
            return redirect(url_for("publico.participe"))
        if not 2 <= len(dados["nome"]) <= 120:
            erros["nome"] = t("Informe seu nome.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", dados["email"]) or len(dados["email"]) > 200:
            erros["email"] = t("Informe um e-mail válido, como nome@empresa.com.br.")
        if tipo == "anuncio" and not 2 <= len(dados["empresa"]) <= 120:
            erros["empresa"] = t("Informe o nome da empresa.")
        if len(dados["telefone"]) > 40:
            erros["telefone"] = t("Use até 40 caracteres.")
        if dados["assunto"] not in (FORMATOS if tipo == "anuncio" else ASSUNTOS):
            erros["assunto"] = t("Escolha uma opção da lista.")
        if not 20 <= len(dados["mensagem"]) <= 5000:
            erros["mensagem"] = t("Escreva entre 20 e 5.000 caracteres.")
        if not erros:
            assunto = f"{dados['assunto']}: {dados['empresa']}" if tipo == "anuncio" else dados["assunto"]
            extras = [f"{rotulo}: {dados[c][:80]}" for c, rotulo in (("onde", "Região"), ("telefone", "Telefone")) if dados[c]]
            db.executar("INSERT INTO pautas (nome, email, assunto, mensagem, recebida_em, tipo) VALUES (?, ?, ?, ?, ?, ?)",
                        dados["nome"], dados["email"], assunto, "\n".join([*extras, "", dados["mensagem"]]).strip(), agora_iso(), tipo)
            flash(t("Mensagem enviada. A redação vai ler e responder pelo e-mail informado, se for o caso."), tipo)
            return redirect(url_for("publico.participe", _anchor=tipo))
    return render_template("participe.html", dados=dados, erros=erros, tipo=tipo, assuntos=ASSUNTOS,
                           formatos=FORMATOS), 400 if erros else 200


@bp.get("/giro/status")
def status_giro():
    """A capa consulta este endereço na primeira execução, enquanto o cache está vazio."""
    return jsonify(pronto=db.um("SELECT 1 FROM noticias LIMIT 1") is not None)


@bp.get("/midia/<path:arquivo>")
def midia(arquivo):
    return send_from_directory(current_app.config["UPLOAD_DIR"], arquivo, max_age=86400 * 30)
