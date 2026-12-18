# Portal Diário + Paraná

Portal de notícias white-label em Flask e SQLite. Reúne chamadas de outros veículos por RSS e publica matérias próprias, misturadas no mesmo fluxo. As matérias próprias saem sempre com o nome do portal.

## Rodar no computador

Requer Python 3.9 ou mais novo. No terminal, dentro da pasta do projeto:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

No Windows, use `python -m venv .venv`, `.venv\Scripts\activate` e `copy .env.example .env`.

- Portal: http://127.0.0.1:5000
- Painel: http://127.0.0.1:5000/admin

O usuário e a senha do painel são `ADMIN_USER` e `ADMIN_PASSWORD`, no arquivo `.env`. Para trocar, edite o `.env` e reinicie. O banco guarda apenas o hash.

Na primeira execução, o banco é criado em `instance/portal.db` com as 6 matérias, as categorias e as fontes. As notícias externas chegam em alguns segundos.

**Porta 5000 ocupada no Mac?** É o Receptor AirPlay. Defina `PORT=5050` no `.env`.

**Recomeçar do zero:** pare o servidor e apague a pasta `instance/`. Isso remove também as matérias e imagens que você criou.

## Estrutura

```
run.py                    execução local
wsgi.py                   entrada para Gunicorn (wsgi:app)
publicar.py               versão estática para a hospedagem gratuita
publicacao/               conteúdo exportado do painel, que vai para a nuvem
.github/workflows/        atualização automática de hora em hora
config.py                 leitura do .env
portal/
  __init__.py             montagem do aplicativo
  whitelabel.py           identidade, categorias e fontes iniciais
  rss.py                  coleta, cache, deduplicação e imagens
  conteudo.py             consultas, busca e escolha das chamadas
  publico.py              páginas do leitor
  admin.py                painel
  seguranca.py            login, CSRF e cabeçalhos
  midia.py                envio de imagens
  texto.py                datas, Markdown e limpeza de HTML
  db.py                   banco de dados
  seed.py                 carga inicial
  conteudo_inicial/*.md   as 6 matérias
  templates/  static/
instance/                 banco e imagens enviadas (fora do Git)
```

## Publicar na nuvem

O site no ar é uma versão estática no GitHub Pages, gratuita. De hora em hora, o GitHub Actions busca as notícias e refaz as páginas. O computador pode ficar desligado.

O painel funciona só no seu computador. Depois de criar ou editar uma matéria, uma fonte ou uma configuração, envie:

```bash
.venv/bin/python publicar.py enviar
```

Vão para a nuvem apenas matérias publicadas, categorias, fontes, configurações e imagens. Senhas, rascunhos e mensagens recebidas ficam no computador. O repositório é público, porque o plano gratuito exige.

Na versão estática, a busca roda no navegador do leitor e a página de contato mostra o e-mail definido em Configurações.

Para ver o resultado antes de enviar: `.venv/bin/python publicar.py exportar` e `.venv/bin/python publicar.py gerar`. O site sai em `_site/`.

## Criar outro portal

Copie o projeto sem a pasta `instance/`, ajuste os valores de `portal/whitelabel.py` e as matérias de `portal/conteudo_inicial/`, e rode. Nome, cores, logotipo, menu, fontes e textos também mudam pelo painel.

## Como o cache funciona

A capa sempre lê do banco. Quando o prazo vence (30 minutos, ajustável em Configurações), a primeira visita dispara a atualização em segundo plano. Cada feed tem no máximo 5 segundos; se falhar, o erro aparece em Fontes RSS e os demais seguem. Chamadas com mais de 15 dias são removidas.
