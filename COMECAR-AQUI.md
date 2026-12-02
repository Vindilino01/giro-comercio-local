# Visita guiada — o que olhar, em que ordem

Este arquivo é para quem nunca viu o projeto. A ordem vai do mais visual
para o mais técnico. Cada passo diz o que você deve **ver** e o que aquilo
prova.

Tempo total: ~25 minutos. Nada aqui exige instalar nada.

---

## 1. O painel (5 min) — comece por aqui

Abra **`docs/painel.html`** com duplo clique. Não precisa de servidor nem de
internet: o arquivo tem 990 KB e carrega tudo embutido.

**O que você vê primeiro:**

- Uma frase grande: *"O Giro recomenda comprar R$ 259.577,64 em 6 fornecedores
  nas 3 lojas."*
- Ao lado: *"Nos últimos 12 meses, a falta de produto custou R$ 2.298.078,12 em
  receita que a prateleira vazia não registrou."*

Esse segundo número é o diferencial do projeto. Todo sistema de varejo mostra
quanto **vendeu**. Este mostra quanto **deixou de vender por falta de produto**
— que é a venda que não aconteceu e por isso não está em lugar nenhum.

**O que experimentar:**

| Ação | O que observar |
|---|---|
| Arraste o **Nível de serviço** de 95% para 99% | O total do pedido sobe. Você está pedindo mais proteção contra falta, e isso imobiliza mais capital. É o trade-off real do varejo. |
| Troque a **Loja** para "Mercadinho da Família" | Os números mudam por loja. O seletor "Todas as lojas" agrupa por loja na tabela. |
| Clique no cabeçalho **Valor** | A tabela reordena. O foco do teclado fica no cabeçalho (acessibilidade). |
| Clique num **fornecedor** na faixa verde | A tabela filtra. A largura de cada bloco é proporcional ao valor do pedido daquele fornecedor. |
| Role até **"Onde a perda se concentra"** | Gráfico de 24 meses. A barra vermelha é o pior mês. |
| Role até o **selo de confiança** | Três lojas, cada uma com a **pior** dimensão de qualidade. Clique em "Ver as 7 dimensões". |
| Clique em **IMPRIMIR** | Gera um PDF de 8 páginas com o pedido completo, agrupado por loja. |

**O que isso prova:** o modelo de dados sustenta uma decisão de negócio.
Não é um diagrama — é uma tela que responde "o que comprar hoje".

---

## 2. O banco de dados (5 min) — o que está por baixo

O PostgreSQL está rodando na porta 5433. Para abrir uma sessão:

```powershell
cd "C:\Users\CPU\Desktop\Projeto A3 - Analise de Dados e Big Data"
.\scripts\pg.ps1 psql
```

Dentro do psql, cole uma por vez:

```sql
-- Quantas linhas existem?
SELECT 'vendas' AS tabela, count(*) FROM prata.venda
UNION ALL SELECT 'itens', count(*) FROM prata.item_venda
UNION ALL SELECT 'snapshots', count(*) FROM prata.estoque_snapshot;

-- A pergunta de negócio: o que comprar hoje?
SELECT produto, fornecedor, estoque_atual, quantidade_sugerida,
       valor_compra_sugerido, situacao
  FROM ouro.mv_sugestao_compra
 WHERE situacao = 'RUPTURA'
 ORDER BY valor_compra_sugerido DESC
 LIMIT 10;

-- O selo de confiança: a pior dimensão de cada loja
SELECT loja, dimensoes_medidas, pior_dimensao_pct, dimensao_critica, selo
  FROM ouro.mv_qualidade_loja;
```

Para sair: `\q`

**O que isso prova:** o painel não é um HTML com números escritos à mão. Ele lê
essas views. Se você mudar um preço no banco e regerar o painel, o número muda.

---

## 3. As verificações (5 min) — a prova de que funciona

Cada comando abaixo imprime OK ou o erro. Rode na pasta do projeto:

```powershell
python scripts\checklist.py        # o resumo de tudo
python -m pytest -q                # 5 suites de teste
python dashboard\verificar.py      # 18 números do painel conferidos contra o banco
node scripts\verificar_painel.js   # 15 verificações no browser
```

O mais interessante é o **gate de confiança**:

```powershell
node scripts\testar_gate_confianca.js
```

Ele força uma loja para 84% de qualidade e mostra o painel **retirando o pedido
daquela loja** do total. É a funcionalidade que o relatório promete na seção
"segundo diferencial": com dado ruim, o sistema não finge precisão.

---

## 4. Se algo der errado

| Problema | O que fazer |
|---|---|
| O painel abre em branco | Use Edge ou Chrome. Firefox antigo não suporta os recursos de CSS usados. |
| `pg_isready` diz que não está no ar | `.\scripts\pg.ps1 start` |
| Quer regerar o painel | `python dashboard/gerar.py` |
| Quer o relatório em Word | Ele sai do repositório: rode `python src\relatorio_docx.py` e mova o `.docx` para fora de `docs/` |
| Quer tudo do zero | `python run_all.py --reset` (cerca de 30 minutos) |

---

## O que ainda falta vocês fazerem

1. **`docs/integrantes.md`** — 7 nomes e RAs. Sem isso a capa do relatório sai
   sem identificação.
2. **`docs/autorizacao-grupo.pdf`** — o documento da professora autorizando o
   grupo de 7. Se o arquivo existir, ele entra como última página do relatório.

Depois disso, para gerar o relatório (que fica **fora** do repositório):

```powershell
python src\relatorio_docx.py
pwsh scripts\atualizar_sumario.ps1
python scripts\checklist.py
```

O `.docx` e o `.pdf` saem em `docs/`. **Mova os dois para fora** antes de
qualquer `git add -A` — o site publica só o painel e o banco.
