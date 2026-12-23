import logging
import re
from datetime import datetime
from hashlib import md5
from pathlib import Path

from flask import Flask, g, render_template, request
from markupsafe import Markup

import config as configuracao

from . import admin, db, idioma, publicidade, publico, seguranca, seed, whitelabel
from .idioma import t
from .texto import data_curta, data_extensa, markdown_seguro, tempo_relativo, FUSO


_versoes = {}


def _versao(arquivo):
    """Resumo do conteúdo. Vai no endereço do arquivo, para o navegador nunca usar uma cópia antiga."""
    try:
        chave = (arquivo, arquivo.stat().st_mtime_ns)
    except OSError:
        return None
    if chave not in _versoes:
        _versoes[chave] = md5(arquivo.read_bytes()).hexdigest()[:8]
    return _versoes[chave]


def create_app(sobrescrever=None):
    app = Flask(__name__)
    app.config.update(configuracao.carregar())
    app.config.update(sobrescrever or {})
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    app.config["DATABASE_PATH"].parent.mkdir(parents=True, exist_ok=True)
    app.config["UPLOAD_DIR"].mkdir(parents=True, exist_ok=True)

    db.registrar(app)
    with app.app_context():
        db.criar_tabelas()
        seed.popular()
        seguranca.sincronizar_admin()

    @app.url_defaults
    def versionar(endpoint, valores):
        if endpoint == "static" and "v" not in valores:
            versao = _versao(Path(app.static_folder) / valores["filename"])
            if versao:
                valores["v"] = versao

    def versionado(caminho):
        """O mesmo para endereços guardados no banco, como o do logotipo."""
        versao = caminho.startswith("/static/") and _versao(Path(app.static_folder) / caminho[8:])
        return f"{caminho}?v={versao}" if versao else caminho

    seguranca.registrar(app)
    app.register_blueprint(publico.bp)
    app.register_blueprint(admin.bp)

    app.jinja_env.filters.update(
        versionado=versionado,
        relativo=lambda v: tempo_relativo(v, idioma.atual()), data=lambda v: data_curta(v, idioma.atual()),
        data_extensa=lambda v: data_extensa(v, idioma.atual()), markdown=markdown_seguro
    )

    def endereco_pagina(numero):
        """Na versão estática, cada página da lista é um arquivo: /giro, /giro-2, /giro-3."""
        if app.config["ESTATICO"]:
            return request.path if numero == 1 else f"{request.path}-{numero}"
        return f"?pagina={numero}"

    def folha():
        css = (Path(app.static_folder) / "css" / "site.css").read_text(encoding="utf-8")
        return Markup(re.sub(r"/\*.*?\*/\s*|\n\s*", "", css, flags=re.S))

    @app.context_processor
    def globais():
        cfg = whitelabel.ler()
        return {
            "cfg": cfg,
            "tema": whitelabel.tema(cfg, g.get("estado")),
            "marca": whitelabel.marca(),
            "estado": g.get("estado"),
            "menu": whitelabel.categorias(),
            "menu_estados": whitelabel.estados(),
            "canal_aberto": whitelabel.canal_aberto(),
            "adsense": publicidade.adsense(),
            "espaco": publicidade.espaco,
            "folha": folha,
            "agora": datetime.now(FUSO),
            "idioma": idioma.atual(),
            "t": t,
            "estatico": app.config["ESTATICO"],
            "endereco_pagina": endereco_pagina,
        }

    @app.errorhandler(404)
    def nao_encontrada(_):
        return render_template("erro.html", titulo=t("Página não encontrada"),
                               mensagem=t("O endereço pode ter mudado ou a matéria saiu do ar.")), 404

    @app.errorhandler(400)
    def requisicao_invalida(erro):
        return render_template("erro.html", titulo=t("Não foi possível concluir"),
                               mensagem=t(erro.description)), 400

    @app.errorhandler(413)
    def arquivo_grande(_):
        return render_template("erro.html", titulo=t("Arquivo muito grande"),
                               mensagem=t("Envie uma imagem de até 8 MB.")), 413

    @app.errorhandler(500)
    def erro_interno(_):
        return render_template("erro.html", titulo=t("Algo deu errado"),
                               mensagem=t("Recarregue a página em alguns instantes.")), 500

    return app
