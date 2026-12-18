"""Ponto de entrada WSGI. Em produção: gunicorn wsgi:app"""
from portal import create_app

app = create_app()
