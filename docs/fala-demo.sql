-- =====================================================================
-- FALA — DEMONSTRAÇÃO
--
-- Como usar, dentro do psql:
--     \i docs/fala-demo.sql
--
-- Por que um arquivo e nao digitar ao vivo:
--   as tres consultas tem subquery, interval e window function. Digitar
--   isso na frente da banca e onde a demo quebra. Aqui voce digita uma
--   linha e o banco responde. O efeito e o mesmo: o numero sai do banco.
--
-- Os tres numeros abaixo sao os mesmos que aparecem no painel.
-- =====================================================================

\timing on

\echo ''
\echo '=== 1. QUANTO O DONO DEIXOU DE VENDER (12 meses) ==='
\echo '    o painel mostra R$ 2.298.078,12'
\echo ''
select round(sum(receita_perdida_estimada)::numeric, 2) as deixei_de_vender
  from ouro.mv_rupturas
 where data_venda > (select max(data_venda) - interval '12 months'
                       from ouro.fato_vendas);

\echo ''
\echo '=== 2. O PEDIDO DA SEMANA ==='
\echo '    o painel mostra R$ 259.577,64'
\echo ''
select count(*)                                              as produtos_a_comprar,
       round(sum(valor_compra_sugerido)::numeric, 2)         as total_do_pedido
  from ouro.mv_sugestao_compra
 where valor_compra_sugerido > 0;

\echo ''
\echo '=== 3. CURVA ABC: 18,8% dos produtos fazem 79,9% da receita ==='
\echo ''
with receita as (
    select produto_id, sum(valor_liquido) as v
      from ouro.fato_vendas
     group by 1
), acumulado as (
    select v,
           sum(v) over (order by v desc) / sum(v) over () as pct
      from receita
)
select count(*) filter (where pct <= 0.8) as classe_a,
       count(*)                           as total_de_produtos
  from acumulado;

\echo ''
\echo '=== FIM ==='
\echo ''
