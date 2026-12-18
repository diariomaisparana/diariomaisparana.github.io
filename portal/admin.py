"""Painel administrativo."""
import sqlite3

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, url_for)
from flask import session

from . import conteudo, db, midia, rss, seguranca, whitelabel
from .idioma import IDIOMAS
from .seguranca import exige_login
from .texto import agora_iso, markdown_seguro, slugificar

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _campo(nome):
    return request.form.get(nome, "").strip()


# ---------- acesso ----------

@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    if seguranca.logado():
        return redirect(url_for("admin.artigos"))
    erro = None
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if seguranca.bloqueado(ip):
            erro = "Muitas tentativas. Aguarde 5 minutos e tente de novo."
        elif seguranca.autenticar(_campo("usuario"), request.form.get("senha", ""), ip):
            return redirect(url_for("admin.artigos"))
        else:
            erro = "Usuário ou senha incorretos."
    return render_template("admin/entrar.html", erro=erro), 401 if erro else 200


@bp.post("/sair")
def sair():
    session.clear()
    return redirect(url_for("publico.capa"))


# ---------- artigos ----------

@bp.get("/")
@exige_login
def artigos():
    lista = db.todos("SELECT a.*, c.nome AS categoria FROM artigos a LEFT JOIN categorias c "
                     "ON c.id = a.categoria_id ORDER BY a.publicado, COALESCE(a.publicado_em, a.atualizado_em) DESC")
    return render_template("admin/artigos.html", artigos=lista)


def _slug_livre(base, artigo_id):
    base = slugificar(base) or "materia"
    slug, n = base, 2
    while db.um("SELECT 1 FROM artigos WHERE slug = ? AND id != ?", slug, artigo_id):
        slug, n = f"{base}-{n}", n + 1
    return slug


@bp.route("/artigos/novo", methods=["GET", "POST"], defaults={"artigo_id": 0})
@bp.route("/artigos/<int:artigo_id>", methods=["GET", "POST"])
@exige_login
def editar_artigo(artigo_id):
    atual = db.um("SELECT * FROM artigos WHERE id = ?", artigo_id) if artigo_id else None
    if artigo_id and not atual:
        abort(404)
    if request.method == "GET":
        dados = dict(atual) if atual else {"autor": f"Redação {whitelabel.ler()['nome']}", "publicado": 0}
        return render_template("admin/artigo_form.html", a=dados, artigo_id=artigo_id, erros={})

    dados = {c: _campo(c) for c in ("titulo", "linha_fina", "autor", "slug", "corpo", "imagem", "imagem_legenda")}
    dados["categoria_id"] = request.form.get("categoria_id", type=int)
    dados["publicado"] = int(request.form.get("publicado") == "1")
    dados["destaque"] = int("destaque" in request.form)
    erros = {}
    if not dados["titulo"]:
        erros["titulo"] = "Escreva um título."
    if not dados["corpo"]:
        erros["corpo"] = "Escreva o texto da matéria."
    if dados["imagem"] and not midia.endereco_valido(dados["imagem"]):
        erros["imagem"] = "Use um endereço que comece com https://"
    arquivo = request.files.get("arquivo")
    if arquivo and arquivo.filename and not erros:
        try:
            dados["imagem"] = midia.salvar_imagem(arquivo)
        except midia.ImagemInvalida as falha:
            erros["imagem"] = str(falha)
    if erros:
        return render_template("admin/artigo_form.html", a=dados, artigo_id=artigo_id, erros=erros), 400

    dados["autor"] = dados["autor"] or f"Redação {whitelabel.ler()['nome']}"
    dados["slug"] = _slug_livre(dados["slug"] or dados["titulo"], artigo_id)
    dados["imagem"] = dados["imagem"] or None
    dados["atualizado_em"] = agora_iso()
    # A data de publicação é a da primeira vez que a matéria foi ao ar
    dados["publicado_em"] = (atual["publicado_em"] if atual else None) or (agora_iso() if dados["publicado"] else None)
    dados["busca"] = conteudo.texto_busca(dados["titulo"], dados["linha_fina"], dados["corpo"], dados["autor"])

    if dados["destaque"]:  # uma manchete por vez
        db.executar("UPDATE artigos SET destaque = 0 WHERE id != ?", artigo_id)
    colunas = list(dados)
    if atual:
        db.executar(f"UPDATE artigos SET {', '.join(f'{c} = ?' for c in colunas)} WHERE id = ?",
                    *dados.values(), artigo_id)
    else:
        artigo_id = db.executar(f"INSERT INTO artigos ({', '.join(colunas)}) VALUES ({', '.join('?' * len(colunas))})",
                                *dados.values()).lastrowid
    flash("Matéria publicada." if dados["publicado"] else "Rascunho salvo.")
    return redirect(url_for("admin.editar_artigo", artigo_id=artigo_id))


@bp.post("/artigos/<int:artigo_id>/excluir")
@exige_login
def excluir_artigo(artigo_id):
    db.executar("DELETE FROM artigos WHERE id = ?", artigo_id)
    flash("Matéria excluída.")
    return redirect(url_for("admin.artigos"))


@bp.post("/previa")
@exige_login
def previa():
    return markdown_seguro(request.form.get("corpo", ""))


# ---------- fontes RSS ----------

@bp.get("/fontes")
@exige_login
def fontes():
    lista = db.todos("SELECT f.*, c.nome AS categoria, (SELECT COUNT(*) FROM noticias n WHERE n.fonte_id = f.id) "
                     "AS total FROM fontes f LEFT JOIN categorias c ON c.id = f.categoria_id "
                     "ORDER BY f.ativa DESC, c.ordem, f.nome")
    return render_template("admin/fontes.html", fontes=lista)


@bp.route("/fontes/nova", methods=["GET", "POST"], defaults={"fonte_id": 0})
@bp.route("/fontes/<int:fonte_id>", methods=["GET", "POST"])
@exige_login
def editar_fonte(fonte_id):
    atual = db.um("SELECT * FROM fontes WHERE id = ?", fonte_id) if fonte_id else None
    if fonte_id and not atual:
        abort(404)
    if request.method == "GET":
        return render_template("admin/fonte_form.html", f=atual or {"ativa": 1}, fonte_id=fonte_id, erro=None)
    dados = {"nome": _campo("nome"), "url": _campo("url"),
             "categoria_id": request.form.get("categoria_id", type=int), "ativa": int("ativa" in request.form)}
    erro = None
    if not dados["nome"] or not dados["url"].startswith(("http://", "https://")):
        erro = "Informe o nome e um endereço que comece com https://"
    else:
        try:
            if atual:
                db.executar("UPDATE fontes SET nome = ?, url = ?, categoria_id = ?, ativa = ? WHERE id = ?",
                            *dados.values(), fonte_id)
            else:
                db.executar("INSERT INTO fontes (nome, url, categoria_id, ativa) VALUES (?, ?, ?, ?)", *dados.values())
        except sqlite3.IntegrityError:
            erro = "Este endereço já está cadastrado em outra fonte."
    if erro:
        return render_template("admin/fonte_form.html", f=dados, fonte_id=fonte_id, erro=erro), 400
    flash("Fonte salva. Force a atualização para buscar as notícias agora.")
    return redirect(url_for("admin.fontes"))


@bp.post("/fontes/<int:fonte_id>/alternar")
@exige_login
def alternar_fonte(fonte_id):
    db.executar("UPDATE fontes SET ativa = 1 - ativa WHERE id = ?", fonte_id)
    return redirect(url_for("admin.fontes"))


@bp.post("/fontes/<int:fonte_id>/excluir")
@exige_login
def excluir_fonte(fonte_id):
    db.executar("DELETE FROM fontes WHERE id = ?", fonte_id)
    flash("Fonte excluída, junto com as chamadas que vieram dela.")
    return redirect(url_for("admin.fontes"))


@bp.post("/fontes/atualizar")
@exige_login
def forcar_atualizacao():
    resultado = rss.atualizar(current_app.config["DATABASE_PATH"])
    if resultado is None:
        flash("Já existe uma atualização em andamento. Recarregue em alguns segundos.", "aviso")
    else:
        com_erro = len(resultado["erros"])
        flash(f"{resultado['fontes'] - com_erro} de {resultado['fontes']} fontes atualizadas, "
              f"{resultado['novas']} notícias novas.", "aviso" if com_erro else "message")
    return redirect(url_for("admin.fontes"))


# ---------- configurações e categorias ----------

@bp.route("/configuracoes", methods=["GET", "POST"])
@exige_login
def configuracoes():
    if request.method == "GET":
        return render_template("admin/configuracoes.html", v=whitelabel.ler(), erros={}, idiomas=IDIOMAS)
    valores = {c: _campo(c) for c in whitelabel.PADRAO}
    erros = {}
    for obrigatorio in ("nome",):
        if not valores[obrigatorio]:
            erros[obrigatorio] = "Este campo não pode ficar vazio."
    for cor in ("cor_primaria", "cor_destaque", "cor_topo"):
        if not whitelabel.cor_valida(valores[cor]):
            erros[cor] = "Use o formato #RRGGBB."
    if valores["idioma"] not in IDIOMAS:
        erros["idioma"] = "Escolha um idioma da lista."
    if not valores["cache_ttl_minutos"].isdigit() or not 5 <= int(valores["cache_ttl_minutos"]) <= 1440:
        erros["cache_ttl_minutos"] = "Use um número entre 5 e 1440."
    for imagem, envio, largura in (("logo", "arquivo", 1000), ("fundo", "arquivo_fundo", 2000)):
        if valores[imagem] and not midia.endereco_valido(valores[imagem]):
            erros[imagem] = "Use um endereço que comece com https://"
        arquivo = request.files.get(envio)
        if arquivo and arquivo.filename and not erros:
            try:
                valores[imagem] = midia.salvar_imagem(arquivo, largura)
            except midia.ImagemInvalida as falha:
                erros[imagem] = str(falha)
    if erros:
        return render_template("admin/configuracoes.html", v=valores, erros=erros, idiomas=IDIOMAS), 400
    whitelabel.salvar(valores)
    flash("Configurações salvas.")
    return redirect(url_for("admin.configuracoes"))


@bp.route("/categorias", methods=["GET", "POST"])
@exige_login
def categorias():
    if request.method == "POST":
        nome, ordem = _campo("nome"), request.form.get("ordem", 0, type=int)
        categoria_id = request.form.get("id", type=int)
        if not slugificar(nome):
            flash("Informe o nome da categoria.", "aviso")
        elif categoria_id:
            # O endereço não muda ao renomear, para não quebrar links já divulgados
            db.executar("UPDATE categorias SET nome = ?, ordem = ? WHERE id = ?", nome, ordem, categoria_id)
            flash("Categoria salva.")
        else:
            try:
                db.executar("INSERT INTO categorias (nome, slug, ordem) VALUES (?, ?, ?)", nome, slugificar(nome), ordem)
                flash("Categoria criada.")
            except sqlite3.IntegrityError:
                flash("Já existe uma categoria com esse nome.", "aviso")
        return redirect(url_for("admin.categorias"))
    return render_template("admin/categorias.html")


@bp.post("/categorias/<int:categoria_id>/excluir")
@exige_login
def excluir_categoria(categoria_id):
    db.executar("DELETE FROM categorias WHERE id = ?", categoria_id)
    flash("Categoria excluída. Fontes e matérias dela ficaram sem categoria.")
    return redirect(url_for("admin.categorias"))


# ---------- pautas ----------

@bp.get("/pautas")
@exige_login
def pautas():
    return render_template("admin/pautas.html", pautas=db.todos("SELECT * FROM pautas ORDER BY id DESC"))


@bp.post("/pautas/<int:pauta_id>/excluir")
@exige_login
def excluir_pauta(pauta_id):
    db.executar("DELETE FROM pautas WHERE id = ?", pauta_id)
    flash("Mensagem excluída.")
    return redirect(url_for("admin.pautas"))
