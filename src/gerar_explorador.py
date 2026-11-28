"""Gera um explorador do banco em HTML, de um unico arquivo.

POR QUE ESTE ARQUIVO EXISTE
---------------------------
A banca pediu para ver o banco: as tabelas, a interface dele. O caminho
honesto e o `psql` (docs/guia-banca.md), mas digitar SQL na frente de
alguem e o momento em que mais da errado: um erro de sintaxe, uma senha
pedida, uma tabela com nome que a pessoa esqueceu.

Este gerador produz `docs/banco.html`: um navegador do banco que abre
com duplo clique, sem terminal, sem senha, sem internet. A pessoa clica
na tabela e ve colunas, tipos, chaves, indices, constraints e cinco
linhas de amostra.

O QUE ELE NAO E
---------------
Nao e o banco ao vivo. E um retrato do catalogo no momento da geracao,
e a pagina diz isso com a data. Para dado ao vivo, o caminho e o psql -
e o explorador tem o link para o guia.

Essa distincao importa: apresentar um retrato como se fosse consulta ao
vivo seria a mesma mentira que o projeto recusa em todo lugar.

Uso:
    python src/gerar_explorador.py
"""

from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).parent.parent
SAIDA = RAIZ / "docs" / "banco.html"
FONTES = RAIZ / "dashboard" / "fonts"


def ler_catalogo(conn):
    """Le tudo o que a pagina mostra, numa passada."""
    dados: dict = {"schemas": {}}

    with conn.cursor() as cur:
        # ---- schemas ----
        cur.execute("""
            select n.nspname
              from pg_namespace n
             where n.nspname in ('prata','ouro','gov')
             order by 1
        """)
        for (s,) in cur.fetchall():
            dados["schemas"][s] = {"nome": s, "tabelas": []}

        # ---- relacoes (tabela, particionada, view materializada) ----
        cur.execute("""
            select n.nspname, c.relname, c.relkind,
                   c.relispartition,
                   coalesce(s.n_live_tup, 0) as estimativa,
                   pg_total_relation_size(c.oid) as bytes
              from pg_class c
              join pg_namespace n on n.oid = c.relnamespace
              left join pg_stat_user_tables s on s.relid = c.oid
             where n.nspname in ('prata','ouro','gov')
               and c.relkind in ('r','p','m')
               and c.relispartition = false
             order by n.nspname, c.relname
        """)
        relacoes = cur.fetchall()

        for sch, nome, kind, _part, estimativa, tamanho in relacoes:
            # contagem exata: pg_stat depende de ANALYZE e devolve 0
            try:
                cur.execute(f'select count(*) from "{sch}"."{nome}"')
                linhas = cur.fetchone()[0]
            except Exception:
                linhas = estimativa

            tipo = {"r": "tabela", "p": "tabela particionada",
                    "m": "view materializada"}[kind]

            # OID em vez de `%s::regclass`: com nomes como "prata.venda"
            # dentro de laço, o regclass depende do search_path e pode
            # resolver para a relacao errada (ou falhar em silencio e
            # devolver zero colunas). Medido: a versao com regclass lia
            # 358 colunas de 1.476.
            cur.execute("select %s::regclass::oid", (f'"{sch}"."{nome}"',))
            oid = cur.fetchone()[0]

            # ---- tamanho ----
            # `pg_total_relation_size` de uma tabela PARTICIONADA devolve
            # 0: o dado mora nas filhas. Medido: item_venda aparecia como
            # "0 kB" com 4,1 milhoes de linhas na frente. Soma a arvore
            # inteira quando for particionada.
            if kind == "p":
                cur.execute("""
                    select coalesce(sum(pg_total_relation_size(c.oid)), 0)
                      from pg_inherits i
                      join pg_class c on c.oid = i.inhrelid
                     where i.inhparent = %s
                """, (oid,))
                tamanho = int(cur.fetchone()[0] or 0)
                cur.execute("""
                    select coalesce(sum(pg_total_relation_size(c.oid)), 0)
                      from pg_inherits i1
                      join pg_inherits i2 on i2.inhparent = i1.inhrelid
                      join pg_class c on c.oid = i2.inhrelid
                     where i1.inhparent = %s
                """, (oid,))
                tamanho += int(cur.fetchone()[0] or 0)
            else:
                cur.execute("select pg_total_relation_size(%s)", (oid,))
                # int(), nao Decimal: `sum()` do Postgres devolve
                # Decimal, e json.dumps nao serializa Decimal - a geracao
                # quebrava no fim, depois de ler o banco inteiro.
                tamanho = int(cur.fetchone()[0] or 0)

            # ---- colunas ----
            cur.execute("""
                select a.attname,
                       format_type(a.atttypid, a.atttypmod),
                       not a.attnotnull,
                       pg_get_expr(d.adbin, d.adrelid)
                  from pg_attribute a
                  left join pg_attrdef d
                    on d.adrelid = a.attrelid and d.adnum = a.attnum
                 where a.attrelid = %s
                   and a.attnum > 0 and not a.attisdropped
                 order by a.attnum
            """, (oid,))
            colunas = []
            for cn, ct, nulo, default in cur.fetchall():
                colunas.append({"nome": cn, "tipo": ct, "nulo": nulo,
                                "default": default, "pk": False})

            # ---- chave primaria ----
            cur.execute("""
                select a.attname
                  from pg_constraint con
                  join unnest(con.conkey) with ordinality as k(attnum, ord)
                    on true
                  join pg_attribute a
                    on a.attrelid = con.conrelid and a.attnum = k.attnum
                 where con.contype = 'p' and con.conrelid = %s
                 order by k.ord
            """, (oid,))
            pks = {r[0] for r in cur.fetchall()}
            for c in colunas:
                c["pk"] = c["nome"] in pks

            # ---- constraints ----
            # Nas tabelas PARTICIONADAS cada filha tem a sua copia da
            # constraint: `item_venda` listava 57 (43 copias da mesma FK),
            # o que poluia a leitura na frente da banca. Aqui so entram as
            # da tabela mae, que sao as que valem no modelo.
            cur.execute("""
                select con.conname,
                       case con.contype
                         when 'p' then 'PRIMARY KEY'
                         when 'f' then 'FOREIGN KEY'
                         when 'u' then 'UNIQUE'
                         when 'c' then 'CHECK'
                         when 'x' then 'EXCLUDE'
                         else con.contype::text end,
                       pg_get_constraintdef(con.oid)
                  from pg_constraint con
                 where con.conrelid = %s
                 order by case con.contype
                            when 'p' then 1 when 'u' then 2
                            when 'f' then 3 else 4 end, con.conname
            """, (oid,))
            constraints = [{"nome": n, "tipo": t, "def": d}
                           for n, t, d in cur.fetchall()]

            # Nas particionadas, a definicao da FK mae aponta para a mae;
            # as definicoes das filhas apontam para as filhas. Deduplica
            # pela assinatura sem o nome da constraint.
            vistos = set()
            unicas = []
            for c in constraints:
                assinatura = (c["tipo"], c["def"])
                if assinatura in vistos:
                    continue
                vistos.add(assinatura)
                unicas.append(c)
            constraints = unicas

            # ---- indices ----
            cur.execute("""
                select i.relname, pg_get_indexdef(x.indexrelid),
                       pg_relation_size(x.indexrelid)
                  from pg_index x
                  join pg_class i on i.oid = x.indexrelid
                 where x.indrelid = %s
                 order by pg_relation_size(x.indexrelid) desc
                 limit 12
            """, (oid,))
            indices = [{"nome": n, "def": d, "bytes": b}
                       for n, d, b in cur.fetchall()]

            # ---- amostra (5 linhas) ----
            amostra = {"colunas": [], "linhas": []}
            if kind in ("r", "p") and linhas > 0:
                try:
                    cur.execute(f'select * from "{sch}"."{nome}" limit 5')
                    amostra["colunas"] = [d.name for d in cur.description]
                    for r in cur.fetchall():
                        amostra["linhas"].append([
                            None if v is None else str(v) for v in r
                        ])
                except Exception:
                    pass

            dados["schemas"][sch]["tabelas"].append({
                "nome": nome, "tipo": tipo, "linhas": linhas,
                "bytes": tamanho, "colunas": colunas,
                "constraints": constraints, "indices": indices,
                "amostra": amostra,
            })

        # ---- totais reais, sem depender do que foi percorrido ----
        # Chaves estrangeiras: conta do catalogo, incluindo as copias em
        # cada particao. Somar so as 33 tabelas logicas dava 77; o banco
        # tem 249, e e esse numero que o guia da banca cita.
        cur.execute("""
            select count(*) from pg_constraint con
              join pg_namespace n on n.oid = con.connamespace
             where con.contype = 'f'
               and n.nspname in ('prata','ouro','gov')
        """)
        dados["n_fk"] = cur.fetchone()[0]

        cur.execute("""
            select count(*) from pg_indexes
             where schemaname in ('prata','ouro','gov')
        """)
        dados["n_indices"] = cur.fetchone()[0]

        cur.execute("""
            select pg_size_pretty(sum(pg_database_size(datname)))
              from pg_database where datname in ('giro','giro_qualidade')
        """)
        dados["disco"] = cur.fetchone()[0]

    return dados


def fonte_base64(nome: str) -> str:
    import base64
    p = FONTES / nome
    if not p.exists():
        return ""
    return base64.b64encode(p.read_bytes()).decode("ascii")


def brl(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def kb(n: int) -> str:
    if n >= 1024 ** 2:
        return f"{n / 1024 ** 2:.1f} MB"
    return f"{n / 1024:.0f} kB"


def montar_html(dados: dict) -> str:
    gerado = datetime.now().strftime("%d/%m/%Y às %H:%M")

    # Resumo para o cabecalho.
    # As FKs sao contadas direto do catalogo, NAO somando as constraints
    # das tabelas lógicas: `venda` e `item_venda` sao particionadas, e
    # cada uma das 43 filhas tem a sua copia da constraint. Somar as 33
    # logicas dava 77; o banco tem 249 - o numero que o guia cita.
    n_tab = sum(len(s["tabelas"]) for s in dados["schemas"].values())
    n_col = sum(len(t["colunas"])
                for s in dados["schemas"].values() for t in s["tabelas"])
    n_fk = dados.get("n_fk", 0)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Giro — o banco de dados</title>
<style>
@font-face {{
  font-family: 'Piazzolla';
  font-style: normal;
  font-weight: 400 700;
  font-display: block;
  src: url(data:font/woff2;base64,{fonte_base64("piazzolla-latin.woff2")}) format('woff2');
}}
@font-face {{
  font-family: 'Archivo';
  font-style: normal;
  font-weight: 400 700;
  font-display: block;
  src: url(data:font/woff2;base64,{fonte_base64("archivo-latin.woff2")}) format('woff2');
}}
:root {{
  --paper: #f1f0ea; --paper-2: #e7e5dc; --paper-3: #dcd9ce;
  --ink: #16211c; --ink-2: #4a554e; --ink-3: #5e6961;
  --rule: #c9c7be; --rule-2: #a9a79c;
  --green: #0b4f3c; --green-deep: #073a2c; --green-wash: #e2e9e5;
  --ochre: #8a5a00; --red: #a8231b;
  --sans: 'Archivo', 'Segoe UI', system-ui, sans-serif;
  --serif: 'Piazzolla', Georgia, serif;
  --mono: 'Cascadia Mono', 'Consolas', ui-monospace, monospace;
}}
* {{ box-sizing: border-box; }}
html {{ font-size: 16px; }}
body {{
  margin: 0; background: var(--paper); color: var(--ink);
  font-family: var(--sans); font-size: .875rem; line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}}
::selection {{ background: var(--green); color: var(--paper); }}

/* ---- cabecalho ---- */
.topo {{
  background: var(--green); color: var(--paper);
  padding: .75rem 1.5rem; position: sticky; top: 0; z-index: 20;
  display: flex; align-items: baseline; gap: 1.5rem; flex-wrap: wrap;
}}
.topo__marca {{
  font-family: var(--serif); font-size: 1.35rem; font-weight: 700;
  letter-spacing: -.02em;
}}
.topo__sub {{ font-size: .8rem; opacity: .82; }}
.topo__meta {{ margin-left: auto; font-size: .72rem; opacity: .82; }}

/* ---- aviso de retrato ---- */
.aviso {{
  background: var(--green-wash); border-bottom: 1px solid var(--rule);
  padding: .5rem 1.5rem; font-size: .78rem; color: var(--ink-2);
}}
.aviso b {{ color: var(--green-deep); }}
.aviso a {{ color: var(--green-deep); }}

/* ---- corpo ---- */
.corpo {{
  display: grid; grid-template-columns: 19rem minmax(0, 1fr);
  min-height: calc(100vh - 7rem);
}}

/* ---- coluna de tabelas ---- */
.lado {{
  border-right: 1px solid var(--rule); padding: 1rem 0;
  position: sticky; top: 4.4rem; align-self: start;
  max-height: calc(100vh - 4.4rem); overflow-y: auto;
}}
.busca {{
  width: calc(100% - 2rem); margin: 0 1rem .75rem;
  padding: .4rem .55rem; font: inherit; font-size: .8rem;
  border: 1px solid var(--rule-2); background: transparent;
  color: var(--ink);
}}
.busca::placeholder {{ color: var(--ink-3); }}
.busca:focus-visible {{ outline: 2px solid var(--green); outline-offset: 2px; }}

.schema {{ margin-bottom: .25rem; }}
.schema__nome {{
  display: block; padding: .35rem 1rem;
  font-size: .68rem; letter-spacing: .1em; text-transform: uppercase;
  color: var(--ink-3); font-weight: 600;
}}
.schema__nome small {{ text-transform: none; letter-spacing: 0; opacity: .7; }}
.tabelas {{ list-style: none; margin: 0; padding: 0; }}
.tabelas button {{
  display: flex; justify-content: space-between; gap: .5rem;
  width: 100%; padding: .3rem 1rem .3rem 1.35rem;
  border: 0; background: transparent; cursor: pointer;
  font: inherit; font-size: .8rem; color: var(--ink-2); text-align: left;
}}
.tabelas button:hover {{ background: var(--paper-2); color: var(--ink); }}
.tabelas button[aria-current="true"] {{
  background: var(--green); color: var(--paper);
}}
.tabelas button[aria-current="true"] .n {{ color: #c8d3cb; }}
.tabelas .n {{
  font-family: var(--mono); font-size: .68rem; color: var(--ink-3);
  font-variant-numeric: tabular-nums; white-space: nowrap;
}}
.tabelas button:focus-visible {{ outline: 2px solid var(--green); outline-offset: -2px; }}

/* ---- painel ---- */
.painel {{ padding: 1.25rem 1.75rem 4rem; min-width: 0; }}
.painel__vazio {{ color: var(--ink-3); font-size: .9rem; max-width: 46ch; }}

.cab {{ border-bottom: 2px solid var(--ink); padding-bottom: .5rem; margin-bottom: 1rem; }}
.cab h1 {{
  font-family: var(--serif); font-size: 1.65rem; font-weight: 600;
  margin: 0 0 .1rem; letter-spacing: -.015em;
}}
.cab__tipo {{ font-size: .8rem; color: var(--ink-2); }}
.cab__tipo b {{ color: var(--green-deep); }}

h2 {{
  font-family: var(--sans); font-size: .68rem; font-weight: 600;
  letter-spacing: .1em; text-transform: uppercase; color: var(--ink-3);
  margin: 1.5rem 0 .4rem;
}}
h2:first-of-type {{ margin-top: 0; }}

table {{ width: 100%; border-collapse: collapse; font-size: .78rem; }}
th {{
  text-align: left; font-size: .66rem; letter-spacing: .06em;
  text-transform: uppercase; color: var(--ink-3); font-weight: 600;
  padding: .3rem .4rem; border-bottom: 1px solid var(--ink);
  white-space: nowrap; vertical-align: bottom;
}}
td {{
  padding: .3rem .4rem; border-bottom: 1px solid var(--rule);
  vertical-align: top;
}}
td.mono, .mono {{ font-family: var(--mono); font-size: .72rem; }}
td.tipo {{ color: var(--ochre); font-family: var(--mono); font-size: .7rem; }}
.pk {{ color: var(--green-deep); font-weight: 600; }}
.pk::before {{ content: "◆ "; font-size: .6em; }}
.nulo-sim {{ color: var(--ink-3); }}
.def {{ color: var(--ink-3); font-family: var(--mono); font-size: .68rem;
        max-width: 22rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.tag {{
  display: inline-block; padding: 0 .3rem; font-size: .62rem;
  letter-spacing: .05em; text-transform: uppercase;
  border: 1px solid var(--rule-2); color: var(--ink-2); white-space: nowrap;
}}
.tag--fk {{ border-color: var(--ochre); color: var(--ochre); }}
.tag--pk {{ border-color: var(--green); color: var(--green-deep); }}

.amostra {{ overflow-x: auto; border-bottom: 1px solid var(--ink); }}
.amostra table {{ font-size: .72rem; }}
.amostra th {{ background: var(--paper-2); position: sticky; top: 0; }}
.amostra td {{ white-space: nowrap; max-width: 18rem; overflow: hidden;
               text-overflow: ellipsis; }}
.null {{ color: var(--ink-3); font-style: italic; }}

.rodape {{
  margin-top: 2.5rem; padding-top: .75rem;
  border-top: 1px solid var(--rule); font-size: .72rem; color: var(--ink-3);
}}
.rodape code {{ font-family: var(--mono); font-size: .7rem; color: var(--ink-2); }}

@media (max-width: 860px) {{
  .corpo {{ grid-template-columns: 1fr; }}
  .lado {{ position: static; max-height: 16rem; border-right: 0;
           border-bottom: 1px solid var(--rule); }}
  .painel {{ padding: 1rem; overflow-x: hidden; }}
  /* A amostra tem ate 16 colunas. Em 390px ela precisa rolar DENTRO do
     proprio bloco; sem `max-width: 100%` o conteudo empurra o documento
     inteiro e a pagina estoura 163px (medido). */
  .amostra {{ max-width: 100%; }}
  table {{ table-layout: auto; }}
  .painel > table {{ display: block; overflow-x: auto; }}
}}
@media print {{
  .lado, .busca, .aviso {{ display: none; }}
  .corpo {{ display: block; }}
  .tabela-bloco {{ break-inside: avoid; }}
}}
</style>
</head>
<body>

<header class="topo">
  <span class="topo__marca">Giro</span>
  <span class="topo__sub">o banco de dados</span>
  <span class="topo__meta">{n_tab} tabelas · {brl(n_col)} colunas · {n_fk} chaves estrangeiras · {dados.get('disco', '')}</span>
</header>

<div class="aviso">
  <b>Retrato do catálogo, gerado em {gerado}.</b>
  Esta página mostra a estrutura e uma amostra de 5 linhas por tabela.
  Para consultar dado ao vivo, use o <code>psql</code> — o roteiro está em
  <a href="guia-banca.md">docs/guia-banca.md</a>.
</div>

<div class="corpo">
  <nav class="lado" aria-label="Tabelas do banco">
    <input class="busca" id="busca" type="search"
           placeholder="filtrar tabela…" aria-label="Filtrar tabela por nome">
    <div id="arvore"></div>
  </nav>

  <main class="painel" id="painel">
    <p class="painel__vazio">
      Escolha uma tabela à esquerda. Cada uma mostra as colunas com tipo e
      chave, as constraints, os índices e uma amostra de 5 linhas.
    </p>
  </main>
</div>

<script>
const DADOS = {json.dumps(dados, ensure_ascii=False)};
</script>
<script>
(function () {{
  const arvore = document.getElementById('arvore');
  const painel = document.getElementById('painel');
  const busca = document.getElementById('busca');
  let atual = null;

  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  const num = (n) => n.toLocaleString('pt-BR');
  const kb = (b) => b >= 1048576 ? (b / 1048576).toFixed(1) + ' MB'
                                 : Math.round(b / 1024) + ' kB';

  // ---- arvore ----
  function desenharArvore(filtro) {{
    const f = (filtro || '').toLowerCase();
    arvore.textContent = '';

    for (const [sch, dadosSch] of Object.entries(DADOS.schemas)) {{
      const tabs = dadosSch.tabelas.filter(
        (t) => !f || t.nome.toLowerCase().includes(f));

      if (!tabs.length) continue;

      const div = document.createElement('div');
      div.className = 'schema';

      const titulo = document.createElement('span');
      titulo.className = 'schema__nome';
      titulo.innerHTML = esc(sch) +
        ' <small>(' + tabs.length + ')</small>';
      div.appendChild(titulo);

      const ul = document.createElement('ul');
      ul.className = 'tabelas';

      for (const t of tabs) {{
        const li = document.createElement('li');
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.chave = sch + '.' + t.nome;
        b.setAttribute('aria-current',
          atual === b.dataset.chave ? 'true' : 'false');
        b.innerHTML = '<span>' + esc(t.nome) + '</span>' +
                      '<span class="n">' + num(t.linhas) + '</span>';
        b.addEventListener('click', () => selecionar(sch, t.nome));
        li.appendChild(b);
        ul.appendChild(li);
      }}

      div.appendChild(ul);
      arvore.appendChild(div);
    }}

    if (!arvore.children.length) {{
      const p = document.createElement('p');
      p.className = 'painel__vazio';
      p.style.padding = '0 1rem';
      p.textContent = 'Nenhuma tabela com esse nome.';
      arvore.appendChild(p);
    }}
  }}

  // ---- painel da tabela ----
  function selecionar(sch, nome) {{
    atual = sch + '.' + nome;
    for (const b of arvore.querySelectorAll('button')) {{
      b.setAttribute('aria-current',
        b.dataset.chave === atual ? 'true' : 'false');
    }}

    const t = DADOS.schemas[sch].tabelas.find((x) => x.nome === nome);
    if (!t) return;

    const partes = [];

    partes.push(
      '<div class="cab">' +
      '<h1>' + esc(nome) + '</h1>' +
      '<p class="cab__tipo">' + esc(sch) + ' · ' + esc(t.tipo) +
      ' · <b>' + num(t.linhas) + '</b> linhas · ' + kb(t.bytes) +
      '</p></div>'
    );

    // --- colunas ---
    partes.push('<h2>Colunas (' + t.colunas.length + ')</h2>');
    partes.push('<table><thead><tr><th>#</th><th>Coluna</th><th>Tipo</th>' +
                '<th>Nulo</th><th>Padrão</th></tr></thead><tbody>');
    t.colunas.forEach((c, i) => {{
      partes.push(
        '<tr><td class="mono" style="color:var(--ink-3)">' + (i + 1) + '</td>' +
        '<td class="mono' + (c.pk ? ' pk' : '') + '">' + esc(c.nome) + '</td>' +
        '<td class="tipo">' + esc(c.tipo) + '</td>' +
        '<td class="' + (c.nulo ? 'nulo-sim' : '') + '">' +
          (c.nulo ? 'sim' : 'não') + '</td>' +
        '<td class="def" title="' + esc(c.default || '') + '">' +
          esc(c.default || '—') + '</td></tr>'
      );
    }});
    partes.push('</tbody></table>');

    // --- constraints ---
    if (t.constraints.length) {{
      partes.push('<h2>Constraints (' + t.constraints.length + ')</h2>');
      partes.push('<table><thead><tr><th>Nome</th><th>Tipo</th>' +
                  '<th>Definição</th></tr></thead><tbody>');
      for (const c of t.constraints) {{
        const cls = c.tipo === 'FOREIGN KEY' ? 'tag tag--fk'
                  : c.tipo === 'PRIMARY KEY' ? 'tag tag--pk' : 'tag';
        partes.push(
          '<tr><td class="mono">' + esc(c.nome) + '</td>' +
          '<td><span class="' + cls + '">' + esc(c.tipo) + '</span></td>' +
          '<td class="mono" style="font-size:.68rem">' + esc(c.def) + '</td></tr>'
        );
      }}
      partes.push('</tbody></table>');
    }}

    // --- indices ---
    if (t.indices.length) {{
      partes.push('<h2>Índices (' + t.indices.length + ')</h2>');
      partes.push('<table><thead><tr><th>Nome</th><th>Tamanho</th>' +
                  '<th>Definição</th></tr></thead><tbody>');
      for (const ix of t.indices) {{
        partes.push(
          '<tr><td class="mono">' + esc(ix.nome) + '</td>' +
          '<td class="mono" style="white-space:nowrap">' + kb(ix.bytes) + '</td>' +
          '<td class="mono" style="font-size:.66rem">' + esc(ix.def) + '</td></tr>'
        );
      }}
      partes.push('</tbody></table>');
    }}

    // --- amostra ---
    if (t.amostra && t.amostra.colunas.length) {{
      partes.push('<h2>Amostra — 5 primeiras linhas</h2>');
      partes.push('<div class="amostra"><table><thead><tr>');
      for (const c of t.amostra.colunas) {{
        partes.push('<th>' + esc(c) + '</th>');
      }}
      partes.push('</tr></thead><tbody>');
      for (const linha of t.amostra.linhas) {{
        partes.push('<tr>');
        for (const v of linha) {{
          partes.push(v === null
            ? '<td class="null">null</td>'
            : '<td class="mono">' + esc(v) + '</td>');
        }}
        partes.push('</tr>');
      }}
      partes.push('</tbody></table></div>');
    }} else if (t.linhas === 0) {{
      partes.push('<h2>Amostra</h2>');
      partes.push('<p class="painel__vazio">Tabela vazia.</p>');
    }}

    partes.push(
      '<p class="rodape">Para consultar ao vivo, abra o <code>psql</code>: ' +
      'veja <code>docs/guia-banca.md</code>. O MER deste banco está em ' +
      '<a href="mer-prata.svg">docs/mer-prata.svg</a>.</p>'
    );

    painel.innerHTML = partes.join('');
    window.scrollTo({{ top: 0, behavior: 'instant' }});
    history.replaceState(null, '', '#' + sch + '.' + nome);
  }}

  // ---- filtro ----
  busca.addEventListener('input', () => desenharArvore(busca.value));

  // ---- inicial ----
  desenharArvore('');

  // abre a tabela do hash, ou a primeira
  const doHash = location.hash.slice(1);
  if (doHash && doHash.includes('.')) {{
    const [s, n] = doHash.split('.');
    if (DADOS.schemas[s]) selecionar(s, n);
  }}
}})();
</script>
</body>
</html>
"""


def main() -> None:
    import psycopg
    try:
        from src.ingestao import dsn_padrao
    except ModuleNotFoundError:
        import sys
        sys.path.insert(0, str(RAIZ))
        from src.ingestao import dsn_padrao

    with psycopg.connect(dsn_padrao()) as conn:
        dados = ler_catalogo(conn)

    html_saida = montar_html(dados)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(html_saida, encoding="utf-8")

    n_tab = sum(len(s["tabelas"]) for s in dados["schemas"].values())
    n_col = sum(len(t["colunas"])
                for s in dados["schemas"].values() for t in s["tabelas"])
    print(f"tabelas  : {n_tab}")
    print(f"colunas  : {n_col}")
    print(f"arquivo  : {SAIDA.relative_to(RAIZ)} "
          f"({SAIDA.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
