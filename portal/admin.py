"""Painel administrativo."""
import re
import sqlite3
from datetime import datetime

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, url_for)
from flask import session

from . import conteudo, db, midia, publicidade, rss, seguranca, whitelabel
from .idioma import IDIOMAS
from .seguranca import exige_login
from .texto import FUSO, agora_iso, markdown_seguro, slugificar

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
    lista = db.todos("SELECT a.*, c.nome AS categoria, e.nome AS estado FROM artigos a LEFT JOIN categorias c "
                     "ON c.id = a.categoria_id LEFT JOIN estados e ON e.id = a.estado_id ORDER BY a.publicado, COALESCE(a.publicado_em, a.atualizado_em) DESC")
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

    dados = {c: _campo(c) for c in ("titulo", "linha_fina", "autor", "slug", "corpo", "imagem", "imagem_legenda", "patrocinador")}
    dados["categoria_id"] = request.form.get("categoria_id", type=int)
    dados["estado_id"] = request.form.get("estado_id", type=int)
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
    lista = db.todos("SELECT f.*, c.nome AS categoria, e.nome AS estado, (SELECT COUNT(*) FROM noticias n WHERE n.fonte_id = f.id) "
                     "AS total FROM fontes f LEFT JOIN categorias c ON c.id = f.categoria_id "
                     "LEFT JOIN estados e ON e.id = f.estado_id ORDER BY f.ativa DESC, e.ordem, c.ordem, f.nome")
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
    dados = {"nome": _campo("nome"), "url": _campo("url"), "categoria_id": request.form.get("categoria_id", type=int),
             "estado_id": request.form.get("estado_id", type=int), "ativa": int("ativa" in request.form)}
    erro = None
    if not dados["nome"] or not dados["url"].startswith(("http://", "https://")):
        erro = "Informe o nome e um endereço que comece com https://"
    else:
        try:
            if atual:
                db.executar("UPDATE fontes SET nome = ?, url = ?, categoria_id = ?, estado_id = ?, ativa = ? WHERE id = ?",
                            *dados.values(), fonte_id)
            else:
                db.executar("INSERT INTO fontes (nome, url, categoria_id, estado_id, ativa) VALUES (?, ?, ?, ?, ?)",
                            *dados.values())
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
    for campo, formato, exemplo in (
        ("adsense_cliente", publicidade.CLIENTE, "ca-pub- e 16 números"),
        ("adsense_bloco_1", publicidade.BLOCO, "só os números do bloco"),
        ("adsense_bloco_2", publicidade.BLOCO, "só os números do bloco"),
        ("formulario_chave", re.compile(r"[0-9a-fA-F-]{36}"), "a chave de 36 caracteres enviada pelo Web3Forms"),
        ("email_contato", re.compile(r"[^@\s?&]+@[^@\s?&]+\.[^@\s?&]+"), "um e-mail completo"),
    ):
        if valores[campo] and not formato.fullmatch(valores[campo]):
            erros[campo] = f"Use {exemplo}."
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


# ---------- estados ----------

@bp.get("/estados")
@exige_login
def estados():
    lista = db.todos("SELECT e.*, (SELECT COUNT(*) FROM fontes f WHERE f.estado_id = e.id AND f.ativa = 1) AS fontes, "
                     "(SELECT COUNT(*) FROM noticias n JOIN fontes f ON f.id = n.fonte_id WHERE f.estado_id = e.id) AS chamadas "
                     "FROM estados e ORDER BY e.ordem, e.nome")
    return render_template("admin/estados.html", estados=lista)


@bp.route("/estados/novo", methods=["GET", "POST"], defaults={"estado_id": 0})
@bp.route("/estados/<int:estado_id>", methods=["GET", "POST"])
@exige_login
def editar_estado(estado_id):
    atual = db.um("SELECT * FROM estados WHERE id = ?", estado_id) if estado_id else None
    if estado_id and not atual:
        abort(404)
    if request.method == "GET":
        return render_template("admin/estado_form.html", e=atual or {}, estado_id=estado_id, erros={})
    dados = {c: _campo(c) for c in ("nome", "marca", "titulo", "cor", "termos")}
    dados["ordem"] = request.form.get("ordem", 0, type=int)
    dados["logo"] = atual["logo"] if atual else ""
    erros = {c: "Preencha este campo." for c in ("nome", "marca", "titulo") if not dados[c]}
    if not whitelabel.cor_valida(dados["cor"]):
        erros["cor"] = "Use o formato #RRGGBB."
    # O endereço não muda ao renomear, para não quebrar links já divulgados
    slug = atual["slug"] if atual else slugificar(dados["nome"])
    if not atual and not erros and (not slug or db.um("SELECT 1 FROM estados WHERE slug = ?", slug) or _endereco_ocupado(slug)):
        erros["nome"] = "Já existe uma página com esse nome."
    arquivo = request.files.get("arquivo")
    if arquivo and arquivo.filename and not erros:
        try:
            dados["logo"] = midia.salvar_imagem(arquivo, 1000)
        except midia.ImagemInvalida as falha:
            erros["logo"] = str(falha)
    if erros:
        return render_template("admin/estado_form.html", e=dados, estado_id=estado_id, erros=erros), 400
    if atual:
        db.executar(f"UPDATE estados SET {', '.join(f'{c} = ?' for c in dados)} WHERE id = ?", *dados.values(), estado_id)
    else:
        dados["slug"] = slug
        db.executar(f"INSERT INTO estados ({', '.join(dados)}) VALUES ({', '.join('?' * len(dados))})", *dados.values())
    flash("Estado salvo.")
    return redirect(url_for("admin.estados"))


def _endereco_ocupado(slug):
    """O estado mora em /slug e não pode tomar o lugar de /giro, /sobre e outras páginas."""
    return slug in {r.rule.strip("/").split("/")[0] for r in current_app.url_map.iter_rules()}


@bp.post("/estados/<int:estado_id>/excluir")
@exige_login
def excluir_estado(estado_id):
    # Sem isto, as fontes do estado passariam a alimentar a capa nacional
    db.executar("DELETE FROM fontes WHERE estado_id = ?", estado_id)
    db.executar("DELETE FROM estados WHERE id = ?", estado_id)
    flash("Estado excluído, com as fontes e as chamadas dele.")
    return redirect(url_for("admin.estados"))


# ---------- anúncios ----------

def _lugares():
    return {"": "Portal inteiro", "brasil": "Só na parte nacional",
            **{e["slug"]: f"Só em {e['nome']}" for e in whitelabel.estados()}}


@bp.get("/anuncios")
@exige_login
def anuncios():
    return render_template("admin/anuncios.html", anuncios=db.todos("SELECT * FROM anuncios ORDER BY ativo DESC, id DESC"),
                           lugares=_lugares(), hoje=datetime.now(FUSO).date().isoformat())


@bp.route("/anuncios/novo", methods=["GET", "POST"], defaults={"anuncio_id": 0})
@bp.route("/anuncios/<int:anuncio_id>", methods=["GET", "POST"])
@exige_login
def editar_anuncio(anuncio_id):
    atual = db.um("SELECT * FROM anuncios WHERE id = ?", anuncio_id) if anuncio_id else None
    if anuncio_id and not atual:
        abort(404)
    if request.method == "GET":
        return render_template("admin/anuncio_form.html", a=atual or {"ativo": 1}, anuncio_id=anuncio_id, erros={},
                               lugares=_lugares())
    imagens = ("imagem", "largura", "altura", "imagem_celular", "largura_celular", "altura_celular")
    dados = {c: atual[c] if atual else None for c in imagens}
    dados.update({c: _campo(c) for c in ("anunciante", "link", "descricao", "onde", "inicio", "fim")})
    dados["ativo"] = int("ativo" in request.form)
    erros = {c: "Preencha este campo." for c in ("anunciante", "descricao") if not dados[c]}
    if not dados["link"].startswith(("https://", "http://")):
        erros["link"] = "Use um endereço que comece com https://"
    if dados["onde"] not in _lugares():
        dados["onde"] = ""
    for data in ("inicio", "fim"):
        if dados[data] and not re.fullmatch(r"\d{4}-\d\d-\d\d", dados[data]):
            erros["fim"] = "Use datas no formato do calendário."
    if dados["inicio"] and dados["fim"] and dados["fim"] < dados["inicio"]:
        erros["fim"] = "O último dia não pode ser antes do início."
    for envio, sufixo, largura in (("arquivo", "", 1940), ("arquivo_celular", "_celular", 1200)):
        arquivo = request.files.get(envio)
        if arquivo and arquivo.filename and not erros:
            try:
                dados[f"imagem{sufixo}"] = midia.salvar_imagem(arquivo, largura)
                dados[f"largura{sufixo}"], dados[f"altura{sufixo}"] = midia.dimensoes(dados[f"imagem{sufixo}"])
            except midia.ImagemInvalida as falha:
                erros[f"imagem{sufixo}"] = str(falha)
    if not dados["imagem"] and not erros:
        erros["imagem"] = "Envie a imagem do anúncio."
    if erros:
        return render_template("admin/anuncio_form.html", a=dados, anuncio_id=anuncio_id, erros=erros, lugares=_lugares()), 400
    if atual:
        db.executar(f"UPDATE anuncios SET {', '.join(f'{c} = ?' for c in dados)} WHERE id = ?", *dados.values(), anuncio_id)
    else:
        db.executar(f"INSERT INTO anuncios ({', '.join(dados)}) VALUES ({', '.join('?' * len(dados))})", *dados.values())
    flash("Anúncio salvo.")
    return redirect(url_for("admin.anuncios"))


@bp.post("/anuncios/<int:anuncio_id>/excluir")
@exige_login
def excluir_anuncio(anuncio_id):
    db.executar("DELETE FROM anuncios WHERE id = ?", anuncio_id)
    flash("Anúncio excluído.")
    return redirect(url_for("admin.anuncios"))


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
