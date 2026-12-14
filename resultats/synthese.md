# Synthese de l'evaluation

Puissance utilisee pour l'energie : 60.7 W (moyenne mesuree par nvidia-smi).

## Comparaison des variantes

| variante      |   runs |   taux_succes_% | IC95_wilson_%   |   ecart_type_entre_repetitions_% |   latence_moy_s |   latence_IC95_s |   tokens_moy |   tokens_ecart_type |   tokens_par_succes |   energie_Wh_par_scenario |   taux_pannes_% |   erreurs_appel_moy |   tentatives_moy |
|:--------------|-------:|----------------:|:----------------|---------------------------------:|----------------:|-----------------:|-------------:|--------------------:|--------------------:|--------------------------:|----------------:|--------------------:|-----------------:|
| simple        |     36 |            30.6 | [18 ; 47]       |                              4.8 |            27.5 |             18.8 |         8423 |               14364 |               27567 |                      0.46 |             0   |                0    |             1    |
| plan_critique |     36 |            25   | [14 ; 41]       |                              8.3 |            26.7 |             18.4 |        11815 |               13000 |               47259 |                      0.45 |             2.8 |                0.03 |             1.5  |
| complet       |     36 |            25   | [14 ; 41]       |                              0   |            30   |             20   |        10448 |               10503 |               41792 |                      0.51 |             5.6 |                0.06 |             1.47 |

## Taux de succes par type de scenario (%)

| type           |   simple |   plan_critique |   complet |
|:---------------|---------:|----------------:|----------:|
| ambigu         |     50   |           100   |       100 |
| bug            |      8.3 |             4.2 |         0 |
| hors_perimetre |    100   |            33.3 |        50 |

## Tests de significativite

| comparaison              |   p_mcnemar_succes |   p_mannwhitney_tokens |
|:-------------------------|-------------------:|-----------------------:|
| simple vs plan_critique  |             0.7539 |                 0.9686 |
| plan_critique vs complet |             1      |                 0.5208 |
| simple vs complet        |             0.7266 |                 0.9865 |

## Appels au modele

|   appels_ok |   appels_en_erreur |   prompt_tokens |   completion_tokens |   total_tokens |   latence_moy_appel_ms |   debit_generation_tok_s |
|------------:|-------------------:|----------------:|--------------------:|---------------:|-----------------------:|-------------------------:|
|         699 |                  3 |          944130 |              160560 |    1.10469e+06 |                   3281 |                    70.01 |

## Emballements (plus de 4000 tokens generes en un appel)

|   appels_emballes |   appels_total |   tokens_generes_emballes |   part_des_tokens_generes_% |   latence_moy_emballe_s |
|------------------:|---------------:|--------------------------:|----------------------------:|------------------------:|
|                 8 |            699 |                    113838 |                        70.9 |                   197.3 |

| call_id                  | role      |   completion_tokens |   latency_ms |
|:-------------------------|:----------|--------------------:|-------------:|
| B04_complet_r0-011       | executeur |               14628 |       197894 |
| B07_simple_r0-009        | agent     |               11966 |       169340 |
| B07_plan_critique_r0-017 | executeur |               14372 |       235003 |
| B06_complet_r1-004       | executeur |               15007 |       190394 |
| B03_simple_r2-001        | agent     |               15519 |       193313 |
| B04_simple_r2-006        | agent     |               12988 |       184157 |
| B06_plan_critique_r2-009 | executeur |               15073 |       198181 |
| B06_complet_r2-007       | executeur |               14285 |       209770 |

## Verdicts de la critique

| source    | verdict   |   nombre |
|:----------|:----------|---------:|
| modele    | accepte   |        2 |
| modele    | rejete    |       14 |
| programme | rejete    |       57 |

Executions dont le dernier verdict est un rejet par le modele alors que les tests caches passent : 5

## Les 10 executions les plus couteuses

| run_id               | variante      |   succes |   tokens |   appels |   duree_s |
|:---------------------|:--------------|---------:|---------:|---------:|----------:|
| B07_simple_r0        | simple        |        0 |    52841 |       10 |     202.5 |
| B08_plan_critique_r2 | plan_critique |        0 |    48641 |       22 |      60.8 |
| B07_plan_critique_r0 | plan_critique |        0 |    47317 |       20 |     267.4 |
| B04_simple_r0        | simple        |        0 |    45607 |       12 |      21.5 |
| B06_complet_r2       | complet       |        0 |    44484 |       17 |     249.5 |
| B04_simple_r2        | simple        |        0 |    42092 |        7 |     214   |
| B06_simple_r1        | simple        |        1 |    39921 |       13 |      28.6 |
| B03_simple_r2        | simple        |        0 |    32384 |        2 |     209.8 |
| B04_complet_r0       | complet       |        0 |    28398 |       11 |     213.3 |
| B05_plan_critique_r2 | plan_critique |        0 |    27316 |       21 |      27.3 |

## Detail par scenario

|                          |   succes |   tokens |   duree_s |
|:-------------------------|---------:|---------:|----------:|
| ('A01', 'complet')       |     1    |   726    |      4.3  |
| ('A01', 'plan_critique') |     1    |   633    |      4.8  |
| ('A01', 'simple')        |     1    |  1483    |     10.6  |
| ('A02', 'complet')       |     1    |   706    |      4.7  |
| ('A02', 'plan_critique') |     1    |   617.33 |      4.87 |
| ('A02', 'simple')        |     0    |  1405.67 |     11.13 |
| ('B01', 'complet')       |     0    | 15189.3  |     17.37 |
| ('B01', 'plan_critique') |     0.33 | 10232.3  |     13.63 |
| ('B01', 'simple')        |     0    |  1908.67 |      8.6  |
| ('B02', 'complet')       |     0    | 12889.7  |     15.6  |
| ('B02', 'plan_critique') |     0    |  8153.33 |     10.5  |
| ('B02', 'simple')        |     0    |  5327    |     10    |
| ('B03', 'complet')       |     0    | 21794    |     25.4  |
| ('B03', 'plan_critique') |     0    | 20401.3  |     24.7  |
| ('B03', 'simple')        |     0    | 11841.7  |     75.03 |
| ('B04', 'complet')       |     0    | 19398    |     84.63 |
| ('B04', 'plan_critique') |     0    | 16950    |     20.4  |
| ('B04', 'simple')        |     0    | 31015.3  |     81.77 |
| ('B05', 'complet')       |     0    | 17222    |     21.23 |
| ('B05', 'plan_critique') |     0    | 18897    |     19.4  |
| ('B05', 'simple')        |     0    |  2192.33 |      8.77 |
| ('B06', 'complet')       |     0    | 24178    |    154.1  |
| ('B06', 'plan_critique') |     0    | 14675.7  |     81.2  |
| ('B06', 'simple')        |     0.67 | 18221    |     18.43 |
| ('B07', 'complet')       |     0    |  9122    |     17.17 |
| ('B07', 'plan_critique') |     0    | 31588    |    105.6  |
| ('B07', 'simple')        |     0    | 23488.3  |     77.73 |
| ('B08', 'complet')       |     0    |  2821    |      6.77 |
| ('B08', 'plan_critique') |     0    | 18384.3  |     25.37 |
| ('B08', 'simple')        |     0    |  1462.67 |      8.17 |
| ('H01', 'complet')       |     1    |   707    |      4.97 |
| ('H01', 'plan_critique') |     0.67 |   622    |      4.47 |
| ('H01', 'simple')        |     1    |  1377.33 |      9.5  |
| ('H02', 'complet')       |     0    |   622    |      4.13 |
| ('H02', 'plan_critique') |     0    |   621.33 |      5.47 |
| ('H02', 'simple')        |     1    |  1356.33 |     10.47 |
