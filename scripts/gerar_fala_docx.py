"""Gera a fala do apresentador em Word, para imprimir e segurar na mao.

POR QUE UM DOCX ALEM DO MARKDOWN
--------------------------------
O .md e bom para ler na tela e para editar. Na hora da apresentacao, porem,
o que funciona e uma folha impressa: cabe no bolso, nao apaga com o brilho
do projetor e nao depende de bateria.

O QUE ESTE ARQUIVO FAZ, E O QUE NAO FAZ
---------------------------------------
Ele NAO reescreve o texto. Le o markdown e monta o Word com a mesma
identidade do relatorio (Calibri, teal 0F766E, A4). Se o .md mudar, o .docx
muda junto - uma fonte de verdade so.

Numeros que precisam de protecao (os que a banca cobra) ganham destaque.
O script NAO os recalcula: eles vem do .md, que por sua vez foi conferido
contra o banco. Quem quiser reconferir roda docs/fala-demo.sql.

Uso:
    python scripts/gerar_fala_docx.py
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

RAIZ = Path(__file__).parent.parent
ORIGEM = Path.home() / "Desktop" / "FALA - Demonstracao Fontes e Conclusao.md"
DESTINO = Path.home() / "Desktop" / "FALA - Demonstracao Fontes e Conclusao.docx"

FONTE = "Calibri"
FONTE_MONO = "Consolas"

TEAL = RGBColor(0x0F, 0x76, 0x6E)
TEAL_ESCURO = RGBColor(0x11, 0x5E, 0x59)
GRAFITE = RGBColor(0x1F, 0x29, 0x37)
VERMELHO = RGBColor(0xB9, 0x1C, 0x1C)
CINZA = RGBColor(0x64, 0x74, 0x8B)
TEAL_HEX = "0F766E"
TEAL_CLARO_HEX = "F0FDFA"
AMBAR_CLARO_HEX = "FFFBEB"
VERMELHO_CLARO_HEX = "FEF2F2"


# ---------------------------------------------------------------- helpers

def sombra(elemento, cor: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), cor)
    elemento.append(shd)


def sombrear_paragrafo(par, cor: str) -> None:
    pPr = par._p.get_or_add_pPr()
    sombra(pPr, cor)


def borda_esquerda(par, cor: str, tamanho: int = 18) -> None:
    pPr = par._p.get_or_add_pPr()
    bordas = OxmlElement("w:pBdr")
    esq = OxmlElement("w:left")
    esq.set(qn("w:val"), "single")
    esq.set(qn("w:sz"), str(tamanho))
    esq.set(qn("w:space"), "8")
    esq.set(qn("w:color"), cor)
    bordas.append(esq)
    pPr.append(bordas)


def fonte_mono(run) -> None:
    run.font.name = FONTE_MONO
    run.font.size = Pt(9)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for chave in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(chave), FONTE_MONO)


def configurar_estilos(doc) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = FONTE
    normal.font.size = Pt(11)
    normal.font.color.rgb = GRAFITE
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.12

    titulos = {
        "Title": (26, TEAL, 0, 6),
        "Heading 1": (17, TEAL, 20, 8),
        "Heading 2": (13, TEAL_ESCURO, 14, 5),
        "Heading 3": (11.5, GRAFITE, 10, 3),
    }
    for nome, (tam, cor, antes, depois) in titulos.items():
        est = doc.styles[nome]
        est.font.name = FONTE
        est.font.size = Pt(tam)
        est.font.bold = True
        est.font.color.rgb = cor
        est.paragraph_format.space_before = Pt(antes)
        est.paragraph_format.space_after = Pt(depois)
        est.paragraph_format.keep_with_next = True

        # O tema do Word injeta rFonts de tema e italico nas citacoes.
        # Sem limpar, o titulo sai em fonte de tema e a fala em italico.
        rPr = est.element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is not None:
            for atributo in list(rFonts.attrib):
                if atributo.endswith("Theme"):
                    del rFonts.attrib[atributo]
        est.font.italic = False


def pagina(doc) -> None:
    secao = doc.sections[0]
    secao.page_width = Cm(21.0)
    secao.page_height = Cm(29.7)
    secao.left_margin = Cm(2.0)
    secao.right_margin = Cm(2.0)
    secao.top_margin = Cm(1.8)
    secao.bottom_margin = Cm(1.8)
    rodape = secao.footer.paragraphs[0]
    rodape.text = "Giro · fala do apresentador · demonstração, fontes e conclusão"
    rodape.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in rodape.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = CINZA


# ------------------------------------------------------- markup inline

NEGRITO = re.compile(r"\*\*(.+?)\*\*")
CODIGO = re.compile(r"`([^`]+)`")

MARCADOR = re.compile(r"\*\*(?P<forte>.+?)\*\*|`(?P<codigo>[^`]+)`")


def escrever_inline(par, texto: str, cor_padrao=None, tamanho=None, italico=False):
    """Escreve texto com **negrito** e `codigo` convertidos em runs.

    O caso que exige recursao: `**Se o `\\i` falhar**` - negrito por fora,
    codigo por dentro. Um regex unico erra a ordem (o negrito engole as
    crases). Aqui os dois niveis sao resolvidos em chamadas separadas.
    """
    def emitir(trecho: str, forte=False, codigo=False):
        if not trecho:
            return
        run = par.add_run(trecho)
        run.font.name = FONTE
        if tamanho:
            run.font.size = Pt(tamanho)
        if cor_padrao:
            run.font.color.rgb = cor_padrao
        if codigo:
            fonte_mono(run)
        # Atribuir False grava <w:b w:val="0"/>, que ANULA o negrito do
        # estilo. Em titulo isso deixava a Heading 2 sem negrito. So
        # atribui quando for para ligar; o resto herda do estilo.
        if forte:
            run.bold = True
        if italico:
            run.italic = True

    def com_codigo(trecho: str, forte: bool):
        pos = 0
        for m in CODIGO.finditer(trecho):
            emitir(trecho[pos:m.start()], forte=forte)
            emitir(m.group(1), forte=forte, codigo=True)
            pos = m.end()
        emitir(trecho[pos:], forte=forte)

    def com_negrito(trecho: str, forte: bool = False):
        pos = 0
        for m in NEGRITO.finditer(trecho):
            com_codigo(trecho[pos:m.start()], forte)
            com_codigo(m.group(1), True)
            pos = m.end()
        com_codigo(trecho[pos:], forte)

    com_negrito(texto)


# ------------------------------------------------------------ conversor

def converter(md: str, doc) -> None:
    linhas = md.splitlines()
    i = 0
    primeiro_titulo = True

    while i < len(linhas):
        linha = linhas[i]
        crua = linha.rstrip()

        # bloco de codigo
        if crua.startswith("```"):
            i += 1
            bloco = []
            while i < len(linhas) and not linhas[i].startswith("```"):
                bloco.append(linhas[i])
                i += 1
            i += 1
            for texto_sql in bloco:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.4)
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.line_spacing = 1.0
                sombrear_paragrafo(p, "F1F5F9")
                run = p.add_run(texto_sql if texto_sql else " ")
                fonte_mono(run)
            continue

        # tabela
        if crua.startswith("|") and i + 1 < len(linhas) and set(linhas[i + 1].replace("|", "").strip()) <= set("-: "):
            cabecalho = [c.strip() for c in crua.strip("|").split("|")]
            i += 2
            corpo = []
            while i < len(linhas) and linhas[i].strip().startswith("|"):
                corpo.append([c.strip() for c in linhas[i].strip().strip("|").split("|")])
                i += 1
            tabela = doc.add_table(rows=1, cols=len(cabecalho))
            tabela.style = "Table Grid"
            tabela.alignment = WD_TABLE_ALIGNMENT.CENTER
            for j, titulo in enumerate(cabecalho):
                cel = tabela.rows[0].cells[j]
                cel.text = ""
                par = cel.paragraphs[0]
                escrever_inline(par, titulo, cor_padrao=RGBColor(0xFF, 0xFF, 0xFF), tamanho=9.5)
                for run in par.runs:
                    run.bold = True
                sombra(cel._tc.get_or_add_tcPr(), TEAL_HEX)
            for j, linha_cel in enumerate(corpo):
                cells = tabela.add_row().cells
                for k, valor in enumerate(linha_cel[: len(cabecalho)]):
                    cells[k].text = ""
                    escrever_inline(cells[k].paragraphs[0], valor, tamanho=9.5)
                if j % 2 == 1:
                    for cel in cells:
                        sombra(cel._tc.get_or_add_tcPr(), "F8FAFC")
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue

        # regra horizontal
        if crua.strip() == "---":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            pPr = p._p.get_or_add_pPr()
            bordas = OxmlElement("w:pBdr")
            inf = OxmlElement("w:bottom")
            inf.set(qn("w:val"), "single")
            inf.set(qn("w:sz"), "6")
            inf.set(qn("w:space"), "1")
            inf.set(qn("w:color"), "CBD5E1")
            bordas.append(inf)
            pPr.append(bordas)
            i += 1
            continue

        # citacao (fala)
        if crua.startswith(">"):
            bloco = []
            while i < len(linhas) and linhas[i].startswith(">"):
                bloco.append(re.sub(r"^>\s?", "", linhas[i]).rstrip())
                i += 1
            texto = " ".join(b for b in bloco if b)
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.right_indent = Cm(0.2)
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.line_spacing = 1.18
            sombrear_paragrafo(p, TEAL_CLARO_HEX)
            borda_esquerda(p, TEAL_HEX, 24)
            escrever_inline(p, texto, tamanho=11.5)
            continue

        # checkboxes
        if re.match(r"^\s*-\s\[ \]", crua):
            texto = re.sub(r"^\s*-\s\[ \]\s*", "", crua)
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.4)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run("☐  ")
            run.font.name = FONTE
            run.font.size = Pt(12)
            escrever_inline(p, texto, tamanho=10.5)
            i += 1
            continue

        # listas
        m_item = re.match(r"^(\s*)[-*]\s+(?!\[ \])(.+)$", crua)
        if m_item:
            recuo = len(m_item.group(1)) // 2
            texto = m_item.group(2)
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.7 + 0.5 * recuo)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_after = Pt(3)
            escrever_inline(p, "•  " + texto, tamanho=10.5)
            i += 1
            continue

        m_num = re.match(r"^(\s*)\d+\.\s+(.+)$", crua)
        if m_num:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.7)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_after = Pt(3)
            escrever_inline(p, crua.strip(), tamanho=10.5)
            i += 1
            continue

        # titulos
        m_t = re.match(r"^(#{1,4})\s+(.*)$", crua)
        if m_t:
            nivel = len(m_t.group(1))
            texto = m_t.group(2).strip()
            if nivel == 1 and primeiro_titulo:
                p = doc.add_paragraph(style="Title")
                escrever_inline(p, re.sub(r"\*\*", "", texto))
                primeiro_titulo = False
            else:
                p = doc.add_heading(level=min(nivel, 3))
                escrever_inline(p, re.sub(r"\*\*", "", texto))
            i += 1
            continue

        # linha de tempo / dados de cabecalho comecando com **
        if re.match(r"^\*\*[^*]+\*\*:", crua):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(1)
            escrever_inline(p, crua, tamanho=10.5, cor_padrao=CINZA)
            i += 1
            continue

        # paragrafo normal
        if crua.strip():
            p = doc.add_paragraph()
            escrever_inline(p, crua.strip(), tamanho=10.5)
            i += 1
            continue

        i += 1


def main() -> int:
    if not ORIGEM.exists():
        raise SystemExit(f"nao encontrei {ORIGEM}")

    md = ORIGEM.read_text(encoding="utf-8")
    doc = Document()
    configurar_estilos(doc)
    pagina(doc)

    # Capa curta, no alto da primeira pagina - nao e um relatorio, e uma fala.
    converter(md, doc)

    doc.save(DESTINO)
    kb = DESTINO.stat().st_size / 1024
    print(f"OK  {DESTINO}  ({kb:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
