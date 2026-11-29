# De onde vêm os dados — e por que as lojas não existem

> **A pergunta que a banca fez.** "Se são dados públicos, como eles são
> simulados? E essas lojas não existem?"
>
> A resposta curta: **os dados não são públicos. São simulados.** O que é
> público são os *números de referência* que usamos para calibrar a
> simulação. São coisas diferentes, e a frase do rodapé do painel
> confundia as duas. Este documento separa.

---

## 1. A distinção, em uma tabela

| | O que é | De onde vem | Exemplo |
|---|---|---|---|
| **Dado do projeto** | 6,36 milhões de linhas de venda, estoque e pedido | **Gerado por `src/gerador.py`** | "Frango Inteiro vendeu 273 kg na semana" |
| **Número de calibração** | parâmetro que o gerador usa para parecer realista | **Publicado por instituto de pesquisa** | "8,3% dos itens faltam na prateleira, no mundo" |
| **Dado público** | transação real de empresa real | Não temos | — |

**Não temos nenhum dado público de venda.** Não existe dataset aberto com
venda por item-dia, estoque diário, ruptura e pedido de compra de
mercadinho brasileiro ao mesmo tempo. É o primeiro motivo declarado no
cabeçalho do gerador.

O que existe são **estatísticas agregadas** do setor — "a falta média é
8,3%", "a perda no supermercado é 2,52%". Esses números não são dado: são
parâmetro. Servem para o gerador produzir um dataset que se pareça com a
realidade, não para descrever uma loja específica.

---

## 2. Como a calibração funciona, concretamente

O gerador não "copia" o 8,3%. Ele **produz** uma realidade que resulta em
8,3%.

```
Parâmetro no código          O que ele faz
─────────────────────────────────────────────────────────
ponto_reposicao_dias = 14    o dono repõe quando o estoque
                             cobre 14 dias
cobertura_dias = 30          o pedido cobre 30 dias
fracao_sku_mal_gerido = 0.10 10% dos produtos o dono "esquece"
prob_pedido_mal_gerido = 0.34 e, quando esquece, repõe só 34% das vezes
```

Com esses parâmetros, a simulação roda 24 meses e **resulta** em 8,62% de
SKU-dia em falta. Se o resultado fosse 3%, o gerador estaria errado — a
simulação não se pareceria com o setor. Se fosse 20%, seria exagero.

**Medido agora, no banco:**

| Número | Valor | O que é |
|---|---|---|
| 8,3% | benchmark mundial | **parâmetro de entrada** (Gruen et al., 2002) |
| 8,62% | falta no dataset, 24 meses | **resultado** da simulação |
| 8,77% | falta no dataset, 12 meses | resultado na janela da Q01 |

Os três números são diferentes porque medem coisas diferentes. O 8,62%
não é o 8,3% "copiado": é o que a simulação produziu quando calibrada
para aquele patamar. A diferença de 0,32 ponto é o erro da calibração, e
está declarada no relatório.

---

## 3. Por que as lojas não existem

Porque não poderiam existir. Três razões, em ordem de importância:

**1. Nenhum dataset público tem o que o projeto precisa.** O fenômeno
central do Giro é a ruptura truncando a venda. O item falta, a venda
registra zero, mas havia demanda. Modelar isso exige venda por item-dia,
estoque diário e registro de falta na mesma loja, no mesmo dia.
Isso não existe em base aberta.

**2. O projeto precisa injetar defeitos de qualidade em quantidade
conhecida.** A seção 4.5 mede recall: de 44.277 defeitos plantados,
quantos o pipeline pegou. Dataset público não vem com gabarito. Sem
gabarito, não há recall — só opinião.

**3. Reprodutibilidade.** A semente é `20261115`. Quem rodar o gerador
obtém exatamente o mesmo dataset, linha por linha. Isso permite que
qualquer integrante audite qualquer número do relatório.

### Os nomes são fictícios de propósito

| No dataset | Existe? |
|---|---|
| Mercado São Jorge (Santos) | não |
| Mercado Bom Preço (São Vicente) | não |
| Mercadinho da Família (Praia Grande) | não |
| Frango Inteiro, Queijo Sabor Real, Água Nobre | não |
| Distribuidora Central, Atacadão Sul | não |

São nomes plausíveis de comércio de bairro da Baixada Santista, escolhidos
para o dataset parecer familiar. **Nenhum é uma empresa real, e nenhum
número desta tela descreve uma loja que exista.**

> Se algum nome coincidir com uma empresa real, é coincidência. A lista
> foi gerada, não pesquisada.

---

## 4. Então o que o projeto demonstra?

Não demonstra que aquelas três lojas perdem R$ 2,29 milhões por ano. Isso
seria falso.

**Demonstra que o modelo de dados sustenta a decisão.** Especificamente:

| O que se prova | Como se prova | Depende de dado real? |
|---|---|---|
| O schema captura venda, estoque, falta e pedido | 249 FKs, 311 constraints, 25 testes de integridade | não |
| As regras de qualidade detectam defeito | 96,61% de recall contra gabarito de 44.277 defeitos | não |
| A consulta responde em tempo aceitável | 7 de 11 consultas abaixo de 500 ms | não |
| O modelo prevê e sugere compra | 1.260 pares SKU-loja com previsão e sugestão | não |
| O número da tela vem do banco | `select sum(valor_compra_sugerido)` = o total da tela | não |

As cinco coisas são **independentes da origem do dado**. É por isso que a
calibração importa. Ela faz a simulação ter a forma do setor real. A partir
daí o que se avalia é a engenharia, não a acurácia preditiva.

**O que não se demonstra:** que o Giro acertaria a previsão numa loja
real. Isso exigiria rodar sobre dado observado, e é a primeira limitação
declarada na seção 4.7.

---

## 5. O erro que estava no rodapé do painel

A frase original dizia:

> "Os dados são **simulados**, calibrados com números públicos do setor
> (8,3% de falta, **Nielsen**; 10–12% no Brasil, Neogrid)."

Dois problemas:

**1. Ambiguidade.** "Simulados, calibrados com números públicos" pode ser
lido como "os dados são públicos". Não são. A frase agora diz "simulados:
gerados por código, não coletados de nenhuma loja", e deixa a calibração
como oração separada.

**2. A fonte estava errada.** O 8,3% tem outra origem. O estudo é de Gruen,
Corsten e Bharadwaj (2002), encomendado pela GMA/FMI/CIES e financiado pela
Procter & Gamble. Metodologia: 52 estudos, 661 lojas, 32 categorias e 71 mil
consumidores em 29 países. A Nielsen mede ruptura no Brasil, mas não publicou
esse número.

O erro se repetia em cinco lugares. O painel, o gerador, a seção 4.1, as
referências e a nota de método. Todos corrigidos.

---

## 6. As fontes de calibração, com link

| Número usado | Fonte | Link | O que a fonte diz |
|---|---|---|---|
| **8,3%** de falta média mundial | Gruen, Corsten e Bharadwaj (2002), GMA/FMI/CIES | [PDF do estudo](https://www.fmi.org/docs/default-source/education/2002-oos-executive-summary.pdf) · [resumo da FMI](https://www.fmi.org/newsroom/news-archive/view/2002/10/14/new-industry-study-explores-root-causes-of-global-out-of-stock-dilemma) | estudo de 52 pesquisas, 661 lojas, 71 mil consumidores em 29 países |
| **10–12%** de falta no Brasil | Neogrid, Índice de Ruptura | [neogrid.com/noticias](https://neogrid.com/noticias/) | abril/2026: 11,5%; 2025: entre 10,8% e 12,4% |
| **2,79%** de perda no supermercado (ano-base 2024) | Abrappe/KPMG, 8ª Pesquisa | [kpmg.com/br/pt/insights](https://kpmg.com/br/pt/insights/2024/11/pesquisa-abrappe-2024.html) | supermercado convencional: 2,50% (2023) → 2,79% (2024) |
| **2,52%** de perda no supermercado (ano-base 2025) | Abrappe/Protiviti, 9ª Pesquisa | [abrappe.com.br](https://www.abrappe.com.br/) | 2025: supermercado 2,52%; vizinhança 3,01% |
| **31%** trocam de loja quando falta | Gruen et al. (2002) | [PDF do estudo](https://www.fmi.org/docs/default-source/education/2002-oos-executive-summary.pdf) | 31% compram em outra loja, 9% desistem |

> **Sobre a data do estudo de 2002.** É antigo, e isso está declarado. O
> número quase não mudou em duas décadas: o próprio relatório de 2026 da
> Pygmalios diz que "a cifra mal se moveu em vinte anos". A Neogrid mede
> o Brasil mês a mês e confirma a mesma ordem de grandeza.

---

## 7. Como responder em 20 segundos

Se ela perguntar de novo:

> "Os dados de venda são gerados por código — não existe loja real. O que
> é público são os números que calibram a simulação: 8,3% de falta média
> mundial, de um estudo da GMA de 2002, e 10 a 12% no Brasil, do índice
> da Neogrid. A simulação foi ajustada até produzir 8,62% de falta, que é
> próximo do benchmark. O que o trabalho demonstra não é a acurácia numa
> loja real — é que o modelo de dados, as regras de qualidade e as
> consultas funcionam. Isso é independente de o dado ser real ou
> simulado."

**Se ela pedir a prova:** abra `docs/banco.html` e mostre a tabela
`gov.regra_qualidade` (21 regras) e `ouro.mv_sugestao_compra`. Ou rode:

```sql
select count(*) from prata.item_venda;   -- 4.159.608 linhas geradas
select count(*) from gov.regra_qualidade; -- 21 regras
```

**Se ela pedir o link:** `docs/referencias.md`, seção "Mercado e problema".
