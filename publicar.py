"""Versão estática do portal, para hospedagem gratuita.

python publicar.py exportar       grava em publicacao/ o que está no painel
python publicar.py gerar [URL]    atualiza os feeds e monta o site em _site/
python publicar.py enviar         exporta, registra no Git e envia para o GitHub

O GitHub Actions roda o "gerar" de hora em hora (.github/workflows/publicar.yml).
O painel continua só neste computador: senhas, rascunhos e mensagens não saem daqui.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from portal import conteudo, create_app, db, publicidade, rss, whitelabel

RAIZ = Path(__file__).resolve().parent
PACOTE = RAIZ / "publicacao"
SITE = RAIZ / "_site"
HOST = "portal.invalid"  # endereço provisório, trocado pelo definitivo em cada arquivo
PAGINAS = 5              # por editoria


def exportar():
    """Só entra o que é público: nada de usuário, senha, mensagens ou rascunhos."""
    app = create_app()
    with app.app_context():
        dados = {
            "configuracoes": {r["chave"]: r["valor"] for r in db.todos("SELECT * FROM configuracoes ORDER BY chave")
                              if not r["chave"].startswith("_")},
            "categorias": [dict(r) for r in db.todos("SELECT * FROM categorias ORDER BY id")],
            "estados": [dict(r) for r in db.todos("SELECT * FROM estados ORDER BY id")],
            "fontes": [dict(r) for r in db.todos("SELECT id, nome, url, categoria_id, estado_id, ativa FROM fontes ORDER BY id")],
            "anuncios": [dict(r) for r in db.todos("SELECT * FROM anuncios WHERE ativo = 1 ORDER BY id")],
            "artigos": [dict(r) for r in db.todos("SELECT * FROM artigos WHERE publicado = 1 ORDER BY id")],
        }
    texto = json.dumps(dados, ensure_ascii=False, indent=1)
    shutil.rmtree(PACOTE, ignore_errors=True)
    (PACOTE / "midia").mkdir(parents=True)
    for nome in sorted(set(re.findall(r"/midia/([\w.]+)", texto))):
        origem = app.config["UPLOAD_DIR"] / nome
        if origem.exists():
            shutil.copy2(origem, PACOTE / "midia" / nome)
    (PACOTE / "portal.json").write_text(texto + "\n", encoding="utf-8")
    print(f"Exportadas {len(dados['artigos'])} matérias e {len(dados['fontes'])} fontes para publicacao/")


def importar(dados):
    """Deixa o banco igual ao pacote, sem perder as chamadas já coletadas das fontes que continuam."""
    db.executar("DELETE FROM artigos")
    db.executar("DELETE FROM anuncios")
    for chave, valor in dados["configuracoes"].items():
        db.executar("INSERT OR REPLACE INTO configuracoes (chave, valor) VALUES (?, ?)", chave, valor)
    mantidas = {(f["id"], f["url"]) for f in dados["fontes"]}
    for f in db.todos("SELECT id, url FROM fontes"):
        if (f["id"], f["url"]) not in mantidas:
            db.executar("DELETE FROM fontes WHERE id = ?", f["id"])
    db.executar("UPDATE fontes SET categoria_id = NULL, estado_id = NULL")
    db.executar("DELETE FROM categorias")
    db.executar("DELETE FROM estados")
    for tabela in ("categorias", "estados", "fontes", "artigos", "anuncios"):
        for linha in dados[tabela]:
            colunas = list(linha)
            db.executar(f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES ({', '.join('?' * len(colunas))}) "
                        f"ON CONFLICT(id) DO UPDATE SET {', '.join(f'{c} = excluded.{c}' for c in colunas)}",
                        *linha.values())


def gerar(endereco, banco=None, atualizar=True):
    endereco = endereco.rstrip("/")
    destino = urlsplit(endereco)
    opcoes = {"ESTATICO": PAGINAS, "UPLOAD_DIR": PACOTE / "midia", "ADMIN_PASSWORD": ""}
    if banco:
        opcoes["DATABASE_PATH"] = Path(banco)
    app = create_app(opcoes)
    with app.app_context():
        importar(json.loads((PACOTE / "portal.json").read_text(encoding="utf-8")))
    if atualizar:
        resultado = rss.atualizar(app.config["DATABASE_PATH"])
        print("Feeds:", resultado)

    def ajustar(texto):
        """Links internos ganham a subpasta do endereço final, se houver."""
        texto = re.sub(r'\b(href|src|srcset|content|action|data-indice)="/(?!/)', rf'\1="{destino.path}/', texto)
        return texto.replace(f"https://{HOST}", endereco).replace(f"https%3A//{HOST}", "https%3A//" + endereco.split("://")[1])

    def gravar(caminho, texto):
        arquivo = SITE / caminho
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(ajustar(texto), encoding="utf-8")

    with app.app_context():
        if not db.um("SELECT 1 FROM noticias LIMIT 1"):
            raise SystemExit("Nenhuma fonte respondeu. O site no ar fica como está.")
        slugs = [a["slug"] for a in conteudo.artigos()]
        estados = [e["slug"] for e in whitelabel.estados()]
        editorias = ["/giro", *(f"/noticias/{e}" for e in estados), *(f"/categoria/{c['slug']}" for c in whitelabel.categorias())]
        ads_txt = publicidade.ads_txt()

    shutil.rmtree(SITE, ignore_errors=True)
    cliente = app.test_client()

    def pagina(url, codigo=200):
        resposta = cliente.get(url, base_url=f"https://{HOST}")
        if resposta.status_code != codigo:
            raise SystemExit(f"{url} respondeu {resposta.status_code}")
        return resposta.text

    gravar("index.html", pagina("/"))
    gravar("404.html", pagina("/endereco-que-nao-existe", 404))
    fixas = ["/busca", "/sobre", "/expediente", "/privacidade", "/participe"]
    fixas += [f"/{e}" for e in estados] + [f"/artigo/{s}" for s in slugs]
    for url in fixas:
        gravar(f"{url[1:]}.html", pagina(url))
    for url in editorias:
        for n in range(1, PAGINAS + 1):
            html = pagina(f"{url}?pagina={n}")
            gravar(f"{url[1:]}{f'-{n}' if n > 1 else ''}.html", html)
            if f'href="{url}-{n + 1}"' not in html:
                break

    for antigo, novo in whitelabel.MUDARAM.items():
        if not (SITE / f"{antigo[1:]}.html").exists():
            gravar(f"{antigo[1:]}.html", f'<!doctype html><meta charset="utf-8"><title>Página mudou de endereço</title>'
                                         f'<link rel="canonical" href="{endereco}{novo}">'
                                         f'<meta http-equiv="refresh" content="0; url={endereco}{novo}">'
                                         f'<a href="{endereco}{novo}">Ir para a nova página</a>')

    with app.test_request_context("/busca", base_url=f"https://{HOST}"):
        macro = app.jinja_env.from_string(
            '{% import "_partes.html" as p with context %}{{ p.chamada(n, nivel=2) }}')
        contexto = {}
        app.update_template_context(contexto)
        itens = [*conteudo.artigos(), *conteudo.noticias(1000, todas=True)]
        indice = [{"b": n["busca"], "h": ajustar(" ".join(macro.render(n=n, **contexto).split()))} for n in itens]
    (SITE / "busca.json").write_text(json.dumps(indice, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    enderecos = "".join(f"<url><loc>{endereco}{u}</loc></url>" for u in ["/", *editorias, *fixas[1:]])
    gravar("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>'
                          f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{enderecos}</urlset>')
    gravar("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {endereco}/sitemap.xml\n")
    if ads_txt:
        gravar("ads.txt", ads_txt)
    shutil.copytree(RAIZ / "portal" / "static", SITE / "static",
                    ignore=shutil.ignore_patterns("admin.*", ".DS_Store"))
    if (PACOTE / "midia").exists():
        shutil.copytree(PACOTE / "midia", SITE / "midia")
    print(f"Site pronto em _site/: {sum(1 for _ in SITE.rglob('*.html'))} páginas, {len(indice)} itens na busca")


def enviar():
    exportar()
    git = lambda *a: subprocess.run(["git", *a], cwd=RAIZ, check=True)
    git("add", "-A")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=RAIZ).returncode:
        git("commit", "-m", "Atualiza o conteúdo do portal")
    git("push")
    print("Enviado. O site atualiza em cerca de dois minutos.")


if __name__ == "__main__":
    comando, *resto = sys.argv[1:] or [""]
    if comando == "gerar":
        gerar(resto[0] if resto else "http://localhost:8000")
    elif comando in ("exportar", "enviar"):
        globals()[comando]()
    else:
        raise SystemExit(__doc__)
