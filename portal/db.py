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
    # Bancos criados antes do campo veículo
    if "veiculo" not in {c["name"] for c in todos("PRAGMA table_info(artigos)")}:
        executar("ALTER TABLE artigos ADD COLUMN veiculo TEXT NOT NULL DEFAULT ''")
    con().commit()


def registrar(app):
    @app.teardown_appcontext
    def fechar(_=None):
        aberta = g.pop("con", None)
        if aberta is not None:
            aberta.close()
