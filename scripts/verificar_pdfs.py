"""Verifica artefatos visiveis de markdown/HTML nos PDFs entregues.

Os PDFs do relatorio e do pitch sairam do repositorio e agora vivem em
`C:\\Users\\CPU\\Desktop\\Relatorio e Pitch - fora do repositorio`. O script
continua util para quem for regerar e conferir: aponta para onde estao e
diz o que conferir.
"""
import re
import sys
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).parent.parent
EXTERNO = Path.home() / "Desktop" / "Relatorio e Pitch - fora do repositorio"

NOMES = ("relatorio-final.pdf", "pitch.pdf")

achados = 0
for nome in NOMES:
    p = EXTERNO / nome
    if not p.exists():
        p = RAIZ / "docs" / nome
    if not p.exists():
        print(f"{nome}: nao encontrado (nem em docs/ nem em {EXTERNO.name})")
        continue
    achados += 1
    d = pymupdf.open(p)
    texto = "\n".join(pag.get_text() for pag in d)

    negrito = len(re.findall(r"\*\*[A-Za-z]", texto))
    comentario = texto.count("<!--")
    placeholder = texto.count("_(preencher)_")
    # formato americano de dinheiro (lc_monetary = C)
    americano = len(re.findall(r"\d{1,3},\d{3}\.\d{2}", texto))

    print(f"{nome}: {d.page_count} paginas  [{p.parent.name}]")
    print(f"  negrito cru        : {negrito}")
    print(f"  comentario HTML    : {comentario}")
    print(f"  placeholder        : {placeholder}")
    print(f"  dinheiro en-US     : {americano}")
    ok = negrito == comentario == placeholder == americano == 0
    print(f"  {'LIMPO' if ok else 'COM PROBLEMAS'}")

if achados == 0:
    sys.exit(1)
