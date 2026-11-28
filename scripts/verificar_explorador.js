// Verifica o explorador do banco (docs/banco.html).
//
// POR QUE ESTE ARQUIVO EXISTE
// ---------------------------
// A banca pediu para ver o banco. O explorador e o caminho de menor risco:
// abre com duplo clique, sem terminal, sem senha. Mas um explorador que
// abre em branco e pior que nao ter - a pessoa fica sem plano B na frente
// da professora.
//
// O que este teste exige:
//
//   1. abre sem erro de JavaScript e sem requisicao externa;
//   2. lista as 33 relacoes (28 tabelas + 5 views materializadas);
//   3. clicar numa tabela mostra colunas, constraints, indices e amostra;
//   4. os numeros do cabecalho batem com o banco (249 FKs, 3,8 GB);
//   5. o filtro funciona;
//   6. nada estoura na horizontal em 390 e 1366.
//
// Uso: node scripts/verificar_explorador.js

const path = require('path');
const p = require('puppeteer-core');

(async () => {
  let falhas = 0;
  const ok = (nome, cond, detalhe) => {
    console.log(`${cond ? 'OK  ' : 'FALHA'} ${nome} — ${detalhe}`);
    if (!cond) falhas++;
  };

  const b = await p.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: 'new',
    args: ['--allow-file-access-from-files'],
  });

  const pg = await b.newPage();
  await pg.setViewport({ width: 1366, height: 900 });

  const erros = [];
  const externos = [];
  pg.on('pageerror', (e) => erros.push(String(e)));
  pg.on('request', (r) => {
    const u = r.url();
    if (!u.startsWith('file://') && !u.startsWith('data:')) externos.push(u);
  });

  await pg.goto('file:///' + path.join(process.cwd(), 'docs', 'banco.html').replace(/\\/g, '/'),
    { waitUntil: 'networkidle0' });
  await new Promise((r) => setTimeout(r, 700));

  ok('sem erro de JavaScript', erros.length === 0, erros.join(' | ') || 'nenhum');
  ok('zero requisicao externa', externos.length === 0, externos.join(' | ') || 'nenhuma');

  // ---- 1. cabecalho ----
  const topo = await pg.evaluate(() =>
    document.querySelector('.topo__meta')?.textContent?.trim() || '');
  ok('cabecalho cita 249 chaves estrangeiras', /249 chaves/.test(topo), topo);
  ok('cabecalho cita 33 tabelas', /33 tabelas/.test(topo), topo);

  // ---- 2. lista ----
  const lista = await pg.evaluate(() => ({
    schemas: [...document.querySelectorAll('.schema__nome')]
      .map((e) => e.textContent.trim()),
    n: document.querySelectorAll('.tabelas button').length,
  }));
  ok('tres schemas listados', lista.schemas.length === 3,
    lista.schemas.join(' · '));
  ok('33 relacoes listadas', lista.n === 33, String(lista.n));

  // ---- 3. clicar mostra detalhe ----
  const nomes = await pg.evaluate(() =>
    [...document.querySelectorAll('.tabelas button')].map((b) => b.dataset.chave));
  ok('lista inclui venda e item_venda',
    nomes.includes('prata.venda') && nomes.includes('prata.item_venda'),
    `${nomes.length} chaves`);

  // abre item_venda (a maior tabela)
  await pg.evaluate(() => {
    [...document.querySelectorAll('.tabelas button')]
      .find((b) => b.dataset.chave === 'prata.item_venda').click();
  });
  await new Promise((r) => setTimeout(r, 400));

  const det = await pg.evaluate(() => ({
    titulo: document.querySelector('.cab h1')?.textContent,
    secoes: [...document.querySelectorAll('.painel h2')].map((e) => e.textContent),
    colunas: document.querySelectorAll('.painel table')[0]
      ?.querySelectorAll('tbody tr').length || 0,
    amostra: document.querySelectorAll('.amostra tbody tr').length,
    pks: document.querySelectorAll('.pk').length,
    fks: [...document.querySelectorAll('.tag--fk')].length,
  }));

  ok('clicar abre a tabela', det.titulo === 'item_venda', String(det.titulo));
  ok('mostra colunas', det.colunas === 10, `${det.colunas} colunas`);
  ok('marca as chaves primarias', det.pks === 3, `${det.pks} PKs`);
  ok('mostra constraints com FK', det.fks > 0, `${det.fks} FKs`);
  ok('mostra amostra de 5 linhas', det.amostra === 5, `${det.amostra} linhas`);
  ok('tem secao de indices',
    det.secoes.some((s) => /Índices/i.test(s)), det.secoes.join(' · '));

  // ---- 4. filtro ----
  await pg.type('.busca', 'fato');
  await new Promise((r) => setTimeout(r, 300));
  const filtrado = await pg.evaluate(() =>
    document.querySelectorAll('.tabelas button').length);
  ok('filtro reduz a lista', filtrado > 0 && filtrado < 33, `${filtrado} resultados`);

  await pg.evaluate(() => {
    const b2 = document.querySelector('.busca');
    b2.value = '';
    b2.dispatchEvent(new Event('input', { bubbles: true }));
  });

  // ---- 5. larguras ----
  for (const w of [390, 768, 1366]) {
    await pg.setViewport({ width: w, height: 800 });
    await new Promise((r) => setTimeout(r, 200));
    const m = await pg.evaluate(() => ({
      s: document.documentElement.scrollWidth,
      v: window.innerWidth,
    }));
    ok(`sem estouro em ${w}px`, m.s <= m.v, `${m.s} vs ${m.v}`);
  }

  await b.close();
  console.log('');
  console.log(falhas === 0 ? 'EXPLORADOR OK' : `${falhas} FALHA(S)`);
  process.exit(falhas === 0 ? 0 : 1);
})();
