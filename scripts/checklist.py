"""Lista o que ainda falta para a entrega, de forma objetiva.

Roda as verificacoes e imprime um checklist final. Serve tanto para o
grupo saber o que fazer quanto para responder "esta pronto?" com fatos.

O QUE MUDOU
-----------
O relatorio em Word e o pitch sairam do repositorio: os dois foram
refeitos fora dele. Este checklist conferia o PDF do relatorio e o
pitch.pdf, e passou a falhar por arquivo ausente. Agora ele confere o que
o repositorio publica (o painel e o banco) e as sete secoes do edital nos
markdowns que as produzem.
"""

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent
DOCS = RAIZ / "docs"

# As sete secoes do edital, no arquivo que as escreve.
SECOES = [
    ("4.1 Problema e visao", "01-problema.md"),
    ("4.2 Diagnostico dos dados", "02-diagnostico.md"),
    ("4.3 Escolha do banco", "03-escolha-banco.md"),
    ("4.4 Modelagem", "04-modelagem.md"),
    ("4.5 Qualidade e governanca", "05-qualidade.md"),
    ("4.6 Prova de conceito", "06-prova-conceito.md"),
    ("4.7 Limitacoes e proximos passos", "07-limitacoes.md"),
]


def titulo(t: str) -> None:
    print(f"\n{'=' * 62}\n  {t}\n{'=' * 62}")


def item(ok: bool, texto: str, detalhe: str = "") -> None:
    marca = "OK   " if ok else "FALTA"
    print(f"  [{marca}] {texto}" + (f"  ({detalhe})" if detalhe else ""))


titulo("O QUE O REPOSITORIO PUBLICA")

painel = DOCS / "painel.html"
banco = DOCS / "banco.html"
indice = DOCS / "index.html"

item(painel.exists(), "painel.html",
     f"{painel.stat().st_size / 1024:.0f} KB" if painel.exists() else "")
item(banco.exists(), "banco.html",
     f"{banco.stat().st_size / 1024:.0f} KB" if banco.exists() else "")
item(indice.exists(), "index.html (porta de entrada do Pages)")

for nome in ("relatorio-final.docx", "relatorio-final.pdf", "pitch.pdf", "pitch.html"):
    item(not (DOCS / nome).exists(), f"{nome} fora do repositorio",
         "correto: os dois foram refeitos fora dele" if not (DOCS / nome).exists() else "REAPARECEU")

# --- secoes obrigatorias nos markdowns que produzem o relatorio
titulo("SECOES DO EDITAL")
for rotulo, arquivo in SECOES:
    caminho = DOCS / arquivo
    tem = caminho.exists() and len(caminho.read_text(encoding="utf-8")) > 500
    item(tem, rotulo, arquivo)

titulo("EXIGENCIAS ADICIONAIS")
refs = (DOCS / "referencias.md").read_text(encoding="utf-8")
item("Gruen" in refs, "secao de referencias")
item((DOCS / "08-declaracao-ia.md").exists(), "declaracao de uso de IA (secao 2 do edital)")

titulo("PENDENCIAS QUE DEPENDEM DE VOCES")
autorizacao = list(DOCS.glob("autorizacao-grupo.*"))
item(bool(autorizacao), "autorizacao da professora anexada",
     "salve como docs/autorizacao-grupo.pdf" if not autorizacao else
     autorizacao[0].name)

placeholders = sum(
    1 for linha in (DOCS / "integrantes.md").read_text(encoding="utf-8").splitlines()
    if "preencher" in linha.lower())
item(placeholders == 0, "docs/integrantes.md preenchido",
     f"{placeholders} linhas com placeholder" if placeholders else "ok")

titulo("VERIFICACAO AUTOMATICA")

checagens = [
    ("pytest (5 suites)", [sys.executable, "-m", "pytest", "-q"]),
    ("painel x banco (18)", [sys.executable, "dashboard/verificar.py"]),
    ("runtime do painel (15)", ["node", "scripts/verificar_painel.js"]),
    ("gate de confianca", ["node", "scripts/testar_gate_confianca.js"]),
    ("explorador do banco (16)", ["node", "scripts/verificar_explorador.js"]),
    ("pagina de entrada", ["node", "scripts/verificar_index.js"]),
]

for rotulo, cmd in checagens:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=RAIZ,
                       encoding="utf-8", errors="replace", timeout=1200)
    item(r.returncode == 0, rotulo)

print()
