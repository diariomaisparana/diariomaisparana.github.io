"""Execução local: python run.py"""
import os

from wsgi import app

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    porta = int(os.getenv("PORT", "5000"))
    print(f"\n  Portal:  http://{host}:{porta}\n  Painel:  http://{host}:{porta}/admin\n")
    app.run(host=host, port=porta, debug=not app.config["PRODUCAO"], threaded=True)
