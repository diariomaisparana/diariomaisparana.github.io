"""Acesso ao SQLite. Todas as consultas do projeto passam por aqui."""
import sqlite3
from contextlib import contextmanager

from flask import current_app, g

ESQUEMA = """
CREATE TABLE IF NOT EXISTS configuracoes (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    usuario TEXT NOT NULL,
    senha_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    ordem INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS estados (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    marca TEXT NOT NULL,
    titulo TEXT NOT NULL,
    logo TEXT NOT NULL DEFAULT '',
    cor TEXT NOT NULL,
    termos TEXT NOT NULL DEFAULT '',
    ordem INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS anuncios (
    id INTEGER PRIMARY KEY,
    anunciante TEXT NOT NULL,
    link TEXT NOT NULL,
    descricao TEXT NOT NULL,
    imagem TEXT NOT NULL,
    largura INTEGER NOT NULL,
    altura INTEGER NOT NULL,
    imagem_celular TEXT,
    largura_celular INTEGER,
    altura_celular INTEGER,
    onde TEXT NOT NULL DEFAULT '',
    inicio TEXT NOT NULL DEFAULT '',
    fim TEXT NOT NULL DEFAULT '',
    ativo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS fontes (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    categoria_id INTEGER REFERENCES categorias(id) ON DELETE SET NULL,
    ativa INTEGER NOT NULL DEFAULT 1,
    atualizada_em TEXT,
    erro TEXT
);
CREATE TABLE IF NOT EXISTS noticias (
    id INTEGER PRIMARY KEY,
    fonte_id INTEGER NOT NULL REFERENCES fontes(id) ON DELETE CASCADE,
    veiculo TEXT NOT NULL,
    titulo TEXT NOT NULL,
    titulo_chave TEXT NOT NULL UNIQUE,
    link TEXT NOT NULL UNIQUE,
    resumo TEXT NOT NULL DEFAULT '',
    imagem TEXT,
    imagem_buscada INTEGER NOT NULL DEFAULT 0,
    publicada_em TEXT NOT NULL,
    busca TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_noticias_data ON noticias (publicada_em DESC);
CREATE INDEX IF NOT EXISTS idx_noticias_fonte ON noticias (fonte_id);
CREATE TABLE IF NOT EXISTS artigos (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    titulo TEXT NOT NULL,
    linha_fina TEXT NOT NULL DEFAULT '',
    autor TEXT NOT NULL,
    veiculo TEXT NOT NULL DEFAULT '',
    categoria_id INTEGER REFERENCES categorias(id) ON DELETE SET NULL,
    corpo TEXT NOT NULL,
    imagem TEXT,
    imagem_legenda TEXT NOT NULL DEFAULT '',
    publicado INTEGER NOT NULL DEFAULT 0,
    destaque INTEGER NOT NULL DEFAULT 0,
    publicado_em TEXT,
    atualizado_em TEXT NOT NULL,
    busca TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pautas (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    email TEXT NOT NULL,
    assunto TEXT NOT NULL,
    mensagem TEXT NOT NULL,
    recebida_em TEXT NOT NULL
);
"""


def abrir(caminho):
    con = sqlite3.connect(str(caminho), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


@contextmanager
def conexao_avulsa(caminho):
    """Conexão para uso fora de uma requisição (atualização em segundo plano)."""
    con = abrir(caminho)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def con():
    if "con" not in g:
        g.con = abrir(current_app.config["DATABASE_PATH"])
    return g.con


def todos(sql, *params):
    return con().execute(sql, params).fetchall()


def um(sql, *params):
    return con().execute(sql, params).fetchone()


def executar(sql, *params):
    cursor = con().execute(sql, params)
    con().commit()
    return cursor


def criar_tabelas():
    con().executescript(ESQUEMA)
    # Campos acrescentados depois da primeira versão
    for tabela, coluna, tipo in (
        ("artigos", "veiculo", "TEXT NOT NULL DEFAULT ''"),
        ("artigos", "patrocinador", "TEXT NOT NULL DEFAULT ''"),
        ("artigos", "estado_id", "INTEGER REFERENCES estados(id) ON DELETE SET NULL"),
        ("fontes", "estado_id", "INTEGER REFERENCES estados(id) ON DELETE SET NULL"),
        ("pautas", "tipo", "TEXT NOT NULL DEFAULT 'pauta'"),
    ):
        if coluna not in {c["name"] for c in todos(f"PRAGMA table_info({tabela})")}:
            executar(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}")
    con().commit()


def registrar(app):
    @app.teardown_appcontext
    def fechar(_=None):
        aberta = g.pop("con", None)
        if aberta is not None:
            aberta.close()
