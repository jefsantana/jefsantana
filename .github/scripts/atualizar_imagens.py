"""Guarda no repositório uma cópia de cada imagem externa do README.

Para cada item de .github/imagens-externas.json, baixa a imagem e salva em
assets/externas/. Se o site estiver fora do ar ou devolver algo que não é
imagem, a cópia antiga fica como está, então o perfil nunca quebra.

Também confere se o README ganhou alguma imagem externa nova que ainda não
está na lista. Tudo o que der errado vai para o arquivo PROBLEMAS (lido pelo
workflow, que abre um aviso no GitHub).
"""
import json
import pathlib
import re
import sys
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parents[2]
LISTA = RAIZ / ".github" / "imagens-externas.json"
PASTA = RAIZ / "assets" / "externas"
README = RAIZ / "README.md"
SAIDA_PROBLEMAS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None

config = json.loads(LISTA.read_text(encoding="utf-8"))
PASTA.mkdir(parents=True, exist_ok=True)
problemas = []


def baixar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "readme-imagens/1.0"})
    with urllib.request.urlopen(pedido, timeout=60) as resposta:
        tipo = resposta.headers.get("Content-Type", "")
        return resposta.status, tipo, resposta.read()


def parece_imagem(arquivo, tipo, conteudo):
    if not conteudo:
        return False
    if arquivo.endswith(".svg"):
        inicio = conteudo[:2000].decode("utf-8", "ignore").lower()
        return "<svg" in inicio
    if arquivo.endswith(".png"):
        return conteudo.startswith(b"\x89PNG")
    return tipo.startswith("image/")


for item in config["imagens"]:
    destino = PASTA / item["arquivo"]
    try:
        status, tipo, conteudo = baixar(item["url"])
        if status != 200 or not parece_imagem(item["arquivo"], tipo, conteudo):
            raise ValueError(f"resposta não é uma imagem válida (status {status}, tipo {tipo or 'vazio'})")
        if not destino.exists() or destino.read_bytes() != conteudo:
            destino.write_bytes(conteudo)
            print(f"atualizada: {item['arquivo']}")
    except Exception as erro:  # noqa: BLE001 - qualquer falha vira aviso
        guardada = "a cópia guardada continua no perfil" if destino.exists() else "NÃO há cópia guardada, a imagem vai aparecer quebrada"
        problemas.append(f"- `{item['arquivo']}`: {erro} ({guardada})\n  Origem: {item['url']}")

# Imagens externas no README que não estão protegidas
texto = README.read_text(encoding="utf-8")
conhecidas = {item["url"] for item in config["imagens"]}
for url in sorted(set(re.findall(r'src="(https?://[^"]+)"', texto))):
    if url in conhecidas or any(url.startswith(p) for p in config["externas_permitidas"]):
        continue
    problemas.append(
        f"- Imagem externa nova no README sem cópia guardada: {url}\n"
        "  Para protegê-la, adicione-a em `.github/imagens-externas.json` e troque o link no README por `assets/externas/<arquivo>`."
    )

# Imagens externas que ficam de fora de propósito (ex.: contador de visitas): só confere se estão no ar
for url in sorted(set(re.findall(r'src="(https?://[^"]+)"', texto))):
    if any(url.startswith(p) for p in config["externas_permitidas"]):
        try:
            status, tipo, conteudo = baixar(url)
            if status != 200 or not conteudo:
                raise ValueError(f"status {status}")
        except Exception as erro:  # noqa: BLE001
            problemas.append(f"- Imagem externa fora do ar: {url} ({erro})")

if problemas:
    print("\n".join(problemas))
    if SAIDA_PROBLEMAS:
        SAIDA_PROBLEMAS.write_text("\n".join(problemas) + "\n", encoding="utf-8")
else:
    print("Todas as imagens estão ok.")
