"""Recebimento de imagens. Tudo é reprocessado, então só imagem de verdade é gravada."""
import secrets
import warnings

from flask import current_app, url_for
from PIL import Image, ImageOps


class ImagemInvalida(ValueError):
    pass


def salvar_imagem(arquivo, largura_maxima=1600):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            imagem = Image.open(arquivo.stream, formats=("JPEG", "PNG", "WEBP"))
            imagem = ImageOps.exif_transpose(imagem)
            transparente = imagem.mode in ("RGBA", "LA", "P")
            imagem = imagem.convert("RGBA" if transparente else "RGB")
            imagem.thumbnail((largura_maxima, largura_maxima))
    except Exception as erro:
        raise ImagemInvalida("Envie uma imagem JPG, PNG ou WebP válida.") from erro
    nome = secrets.token_hex(8) + (".png" if transparente else ".jpg")
    destino = current_app.config["UPLOAD_DIR"] / nome
    imagem.save(destino, **({"optimize": True} if transparente else {"quality": 85}))
    return url_for("publico.midia", arquivo=nome)


def dimensoes(endereco):
    """Largura e altura de uma imagem já salva, para reservar o espaço dela na página."""
    with Image.open(current_app.config["UPLOAD_DIR"] / endereco.rsplit("/", 1)[1]) as imagem:
        return imagem.size


def endereco_valido(valor):
    return valor.startswith(("https://", "http://", "/midia/", "/static/"))
