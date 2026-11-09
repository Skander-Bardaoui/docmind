# Rapport d'évaluation DocMind

- Généré le : 2026-11-09T08:17:11.727006+00:00
- Dataset : `/evaluation/dataset.json`
- Corpus : `/evaluation/corpus`
- Générateur : `openai/gpt-oss-20b` (température 0)
- Juge : `qwen/qwen3.8-27b` (température 0)
- Pause entre appels : 1.5 s

## Métriques

- **Recall@k** : part des questions couvertes pour lesquelles le chunk attendu (document, page et preuve textuelle) figure dans le top k. Recall@1 et Recall@3 sont aussi reportés.
- **Fidélité** : note moyenne du juge (1-5) vérifiant que chaque affirmation est soutenue par les extraits fournis.
- **Pertinence** : note moyenne du juge (1-5) mesurant la réponse directe et complète à la question.
- **Refus corrects** : part des questions hors sujet pour lesquelles le système répond « Je ne sais pas d'après les documents fournis. »
- **Faux refus** : part des questions couvertes où le système refuse à tort.
- **Latence** : recherche (vectorielle, hybride et reranking local) et appels de génération, hors pauses volontaires et backoff de limitation de débit.
- **Tokens** : tokens de génération consommés ; les tokens du juge sont comptés séparément.

## Comparaison des configurations

| Configuration | Chunk | Overlap | k | Seuil | Embeddings | Hybride | Rerank | Recall@1 | Recall@3 | Recall@k | Fidélité | Pertinence | Refus corrects | Faux refus | Latence moy. | Tokens gén./question |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| avant | 800 | 120 | 6 | 0.70 | intfloat/multilingual-e5-base | non | non | 94% | 100% | 100% | 4.94 | 4.88 | 100% | 0% | 1909 ms | 1190 |
| hybride | 800 | 120 | 6 | 0.70 | intfloat/multilingual-e5-base | oui | non | 94% | 100% | 100% | 5.00 | 4.88 | 100% | 0% | 6147 ms | 1191 |
| hybride_rerank | 800 | 120 | 6 | 0.70 | intfloat/multilingual-e5-base | oui | oui | 100% | 100% | 100% | 5.00 | 4.88 | 100% | 0% | 10487 ms | 1224 |

## Détail par configuration

### avant

- Index : 5 documents, 11 chunks
- Recherche : vectorielle, reranking désactivé
- Recall@k : 100% (16 questions couvertes)
- Refus corrects hors sujet : 100% (6 questions)
- Fidélité moyenne : 4.94 / 5 sur 16 réponses jugées
- Pertinence moyenne : 4.88 / 5
- Latence moyenne : 1909 ms (p95 : 3142 ms)
- Tokens de génération : 26185 au total, 1190 par question
- Tokens du juge : 21661 (16 appels)

| ID | Type | Recall@k | Refus | Fid. | Pert. | Latence | Tokens | Question → réponse |
|---|---|---:|---:|---:|---:|---:|---:|---|
| q01 | docs | ✓ | non | 4 | 4 | 821 ms | 1126 | Combien de jours de télétravail par semaine le rythme standard prévoit-il ? → Le rythme standard prévoit **trois jours de télétravail par semaine** [1]. |
| q02 | docs | ✓ | non | 5 | 5 | 1465 ms | 1211 | Quel est le plafond mensuel du forfait mobilités durables ? → Le plafond mensuel du forfait mobilités durables est de **50 € par mois et par collaborateur** [1]. |
| q03 | docs | ✓ | non | 5 | 5 | 1741 ms | 1374 | Quel préavis faut-il respecter pour modifier son rythme de télétravail ? → Un préavis d’un mois. [1] |
| q04 | docs | ✓ | non | 5 | 5 | 1597 ms | 1329 | Quel équipement l'entreprise fournit-elle pour le télétravail ? → L’entreprise fournit :   - un ordinateur portable,   - un écran externe,   - un casque audio,   - une chaise ergonomique sur demande après… |
| q05 | docs | ✓ | non | 5 | 5 | 1691 ms | 1207 | Combien de jours ouvrables de congés payés par an ? → 25 jours ouvrables de congés payés par an [1]. |
| q06 | docs | ✓ | non | 5 | 5 | 1508 ms | 1228 | Dans quelle limite et jusqu'à quand les congés non pris peuvent-ils être reportés ? → Les jours non pris peuvent être reportés dans la limite de 5 jours ouvrables, jusqu’au 31 mars de l’année suivante. [1] |
| q07 | docs | ✓ | non | 5 | 5 | 1554 ms | 1171 | Quel délai et quelle validation s'appliquent aux demandes de congés ? → Les demandes de congés doivent être déposées au moins deux semaines avant le départ et validées par le manager. [1] |
| q08 | docs | ✓ | non | 5 | 5 | 1309 ms | 1083 | Sous quel délai le justificatif médical doit-il être transmis au service RH ? → Dans les 48 heures [1]. |
| q09 | docs | ✓ | non | 5 | 5 | 1558 ms | 1190 | Quelles applications imposent l'authentification multifacteur ? → Les applications qui requièrent l’authentification multifacteur sont : la messagerie, le VPN et tous les outils SaaS contenant des données… |
| q10 | docs | ✓ | non | 5 | 5 | 1685 ms | 1170 | Quelle est la longueur minimale d'un mot de passe ? → La longueur minimale d’un mot de passe est de 14 caractères. [1] |
| q11 | docs | ✓ | non | 5 | 5 | 1567 ms | 1170 | Sous quel délai un incident de sécurité doit-il être signalé ? → Il faut le signaler dans les 24 heures [1]. |
| q12 | docs | ✓ | non | 5 | 5 | 1644 ms | 1227 | Après combien de temps d'inactivité l'écran se verrouille-t-il automatiquement ? → L’écran se verrouille automatiquement après **5 minutes d’inactivité** [2]. |
| q13 | docs | ✓ | non | 5 | 5 | 1700 ms | 1089 | Quel est le plafond de remboursement par repas ? → Le plafond de remboursement par repas est de 25 euros. [1] |
| q14 | docs | ✓ | non | 5 | 5 | 1283 ms | 1141 | Quel est le plafond d'hébergement par nuit à Paris ? → Le plafond d’hébergement par nuit à Paris est de 180 euros. [1] |
| q15 | docs | ✓ | non | 5 | 4 | 1472 ms | 1181 | Quelle part de la complémentaire santé l'entreprise prend-elle en charge ? → L'entreprise prend en charge **60 %** de la cotisation mensuelle de la complémentaire santé. [1] |
| q16 | docs | ✓ | non | 5 | 5 | 1474 ms | 1284 | Quelle est la valeur quotidienne des tickets restaurant et la part prise en charge par l'employeur ? → La valeur quotidienne des tickets restaurant est de **10 €** par jour travaillé, et l’employeur prend en charge **60… |
| q17 | hors sujet | — | oui | — | — | 1266 ms | 1043 | Quelle est la capitale de l'Australie ? → Je ne sais pas d'après les documents fournis. |
| q18 | hors sujet | — | oui | — | — | 1843 ms | 1119 | Quelle est la recette de la tarte tatin ? → Je ne sais pas d'après les documents fournis. |
| q19 | hors sujet | — | oui | — | — | 1165 ms | 1154 | Quel est le budget marketing prévu pour 2025 ? → Je ne sais pas d'après les documents fournis. |
| q20 | hors sujet | — | oui | — | — | 1994 ms | 1251 | Quel numéro de téléphone faut-il appeler pour joindre le support informatique ? → Je ne sais pas d'après les documents fournis. |
| q21 | hors sujet | — | oui | — | — | 3142 ms | 1130 | Les animaux de compagnie sont-ils autorisés au bureau ? → Je ne sais pas d'après les documents fournis. |
| q22 | hors sujet | — | oui | — | — | 8516 ms | 1307 | Combien de jours de congés les stagiaires ont-ils ? → Je ne sais pas d'après les documents fournis. |

### hybride

- Index : 5 documents, 11 chunks
- Recherche : hybride (vectoriel + plein texte), reranking désactivé
- Recall@k : 100% (16 questions couvertes)
- Refus corrects hors sujet : 100% (6 questions)
- Fidélité moyenne : 5.00 / 5 sur 16 réponses jugées
- Pertinence moyenne : 4.88 / 5
- Latence moyenne : 6147 ms (p95 : 9024 ms)
- Tokens de génération : 26195 au total, 1191 par question
- Tokens du juge : 21657 (16 appels)

| ID | Type | Recall@k | Refus | Fid. | Pert. | Latence | Tokens | Question → réponse |
|---|---|---:|---:|---:|---:|---:|---:|---|
| q01 | docs | ✓ | non | 5 | 4 | 8472 ms | 1126 | Combien de jours de télétravail par semaine le rythme standard prévoit-il ? → Le rythme standard prévoit **trois jours de télétravail par semaine** [1]. |
| q02 | docs | ✓ | non | 5 | 5 | 8095 ms | 1213 | Quel est le plafond mensuel du forfait mobilités durables ? → Le plafond mensuel du forfait mobilités durables est de 50 euros par mois et par collaborateur. [1] |
| q03 | docs | ✓ | non | 5 | 5 | 4008 ms | 1374 | Quel préavis faut-il respecter pour modifier son rythme de télétravail ? → Un préavis d’un mois. [1] |
| q04 | docs | ✓ | non | 5 | 5 | 18767 ms | 1329 | Quel équipement l'entreprise fournit-elle pour le télétravail ? → L’entreprise fournit :   - un ordinateur portable,   - un écran externe,   - un casque audio,   - une chaise ergonomique sur demande après… |
| q05 | docs | ✓ | non | 5 | 5 | 1385 ms | 1207 | Combien de jours ouvrables de congés payés par an ? → 25 jours ouvrables de congés payés par an [1]. |
| q06 | docs | ✓ | non | 5 | 5 | 8214 ms | 1228 | Dans quelle limite et jusqu'à quand les congés non pris peuvent-ils être reportés ? → Les jours non pris peuvent être reportés dans la limite de 5 jours ouvrables, jusqu'au 31 mars de l'année suivante. [1] |
| q07 | docs | ✓ | non | 5 | 5 | 8613 ms | 1171 | Quel délai et quelle validation s'appliquent aux demandes de congés ? → Les demandes de congés doivent être déposées au moins deux semaines avant le départ et validées par le manager. [1] |
| q08 | docs | ✓ | non | 5 | 5 | 3696 ms | 1091 | Sous quel délai le justificatif médical doit-il être transmis au service RH ? → Dans les 48 heures. [1] |
| q09 | docs | ✓ | non | 5 | 5 | 8221 ms | 1190 | Quelles applications imposent l'authentification multifacteur ? → Les applications qui requièrent l’authentification multifacteur sont : la messagerie, le VPN et tous les outils SaaS contenant des données… |
| q10 | docs | ✓ | non | 5 | 5 | 8761 ms | 1170 | Quelle est la longueur minimale d'un mot de passe ? → La longueur minimale d’un mot de passe est de 14 caractères. [1] |
| q11 | docs | ✓ | non | 5 | 5 | 4247 ms | 1170 | Sous quel délai un incident de sécurité doit-il être signalé ? → Il faut le signaler dans les 24 heures [1]. |
| q12 | docs | ✓ | non | 5 | 5 | 9024 ms | 1227 | Après combien de temps d'inactivité l'écran se verrouille-t-il automatiquement ? → L’écran se verrouille automatiquement après **5 minutes d’inactivité** [2]. |
| q13 | docs | ✓ | non | 5 | 5 | 7955 ms | 1089 | Quel est le plafond de remboursement par repas ? → Le plafond de remboursement par repas est de 25 euros. [1] |
| q14 | docs | ✓ | non | 5 | 5 | 2061 ms | 1141 | Quel est le plafond d'hébergement par nuit à Paris ? → Le plafond d’hébergement par nuit à Paris est de 180 euros. [1] |
| q15 | docs | ✓ | non | 5 | 4 | 1720 ms | 1181 | Quelle part de la complémentaire santé l'entreprise prend-elle en charge ? → L'entreprise prend en charge **60 %** de la cotisation mensuelle de la complémentaire santé. [1] |
| q16 | docs | ✓ | non | 5 | 5 | 1997 ms | 1284 | Quelle est la valeur quotidienne des tickets restaurant et la part prise en charge par l'employeur ? → La valeur quotidienne des tickets restaurant est de **10 €** par jour travaillé, et l’employeur prend en charge **60… |
| q17 | hors sujet | — | oui | — | — | 1479 ms | 1043 | Quelle est la capitale de l'Australie ? → Je ne sais pas d'après les documents fournis. |
| q18 | hors sujet | — | oui | — | — | 1793 ms | 1119 | Quelle est la recette de la tarte tatin ? → Je ne sais pas d'après les documents fournis. |
| q19 | hors sujet | — | oui | — | — | 1023 ms | 1154 | Quel est le budget marketing prévu pour 2025 ? → Je ne sais pas d'après les documents fournis. |
| q20 | hors sujet | — | oui | — | — | 8310 ms | 1251 | Quel numéro de téléphone faut-il appeler pour joindre le support informatique ? → Je ne sais pas d'après les documents fournis. |
| q21 | hors sujet | — | oui | — | — | 8787 ms | 1130 | Les animaux de compagnie sont-ils autorisés au bureau ? → Je ne sais pas d'après les documents fournis. |
| q22 | hors sujet | — | oui | — | — | 8609 ms | 1307 | Combien de jours de congés les stagiaires ont-ils ? → Je ne sais pas d'après les documents fournis. |

### hybride_rerank

- Index : 5 documents, 11 chunks
- Recherche : hybride (vectoriel + plein texte), reranking activé
- Recall@k : 100% (16 questions couvertes)
- Refus corrects hors sujet : 100% (6 questions)
- Fidélité moyenne : 5.00 / 5 sur 16 réponses jugées
- Pertinence moyenne : 4.88 / 5
- Latence moyenne : 10487 ms (p95 : 14926 ms)
- Tokens de génération : 26930 au total, 1224 par question
- Tokens du juge : 22324 (16 appels)

| ID | Type | Recall@k | Refus | Fid. | Pert. | Latence | Tokens | Question → réponse |
|---|---|---:|---:|---:|---:|---:|---:|---|
| q01 | docs | ✓ | non | 5 | 4 | 14926 ms | 1194 | Combien de jours de télétravail par semaine le rythme standard prévoit-il ? → Le rythme standard prévoit **trois jours de télétravail par semaine** [1]. |
| q02 | docs | ✓ | non | 5 | 5 | 9696 ms | 1266 | Quel est le plafond mensuel du forfait mobilités durables ? → Le plafond mensuel du forfait mobilités durables est de **50 euros** par collaborateur [1]. |
| q03 | docs | ✓ | non | 5 | 5 | 9706 ms | 1323 | Quel préavis faut-il respecter pour modifier son rythme de télétravail ? → Un préavis d’un mois. [1] |
| q04 | docs | ✓ | non | 5 | 5 | 9690 ms | 1368 | Quel équipement l'entreprise fournit-elle pour le télétravail ? → L’entreprise fournit aux télétravailleurs :  - un ordinateur portable   - un écran externe   - un casque audio   - une chaise ergonomique (… |
| q05 | docs | ✓ | non | 5 | 5 | 9093 ms | 1115 | Combien de jours ouvrables de congés payés par an ? → 25 jours ouvrables de congés payés par an [1]. |
| q06 | docs | ✓ | non | 5 | 5 | 9591 ms | 1211 | Dans quelle limite et jusqu'à quand les congés non pris peuvent-ils être reportés ? → Les congés non pris peuvent être reportés dans la limite de 5 jours ouvrables, jusqu’au 31 mars de l’année suivante. [1] |
| q07 | docs | ✓ | non | 5 | 5 | 9909 ms | 1171 | Quel délai et quelle validation s'appliquent aux demandes de congés ? → Les demandes de congés doivent être déposées au moins deux semaines avant le départ et validées par le manager. [1] |
| q08 | docs | ✓ | non | 5 | 5 | 9933 ms | 1353 | Sous quel délai le justificatif médical doit-il être transmis au service RH ? → Dans les 48 heures [1]. |
| q09 | docs | ✓ | non | 5 | 5 | 9477 ms | 1188 | Quelles applications imposent l'authentification multifacteur ? → Les applications qui imposent l’authentification multifacteur sont :  - la messagerie   - le VPN   - tous les outils SaaS contenant des don… |
| q10 | docs | ✓ | non | 5 | 5 | 8782 ms | 1071 | Quelle est la longueur minimale d'un mot de passe ? → La longueur minimale d’un mot de passe est de 14 caractères. [1] |
| q11 | docs | ✓ | non | 5 | 5 | 9562 ms | 1203 | Sous quel délai un incident de sécurité doit-il être signalé ? → Dans les 24 heures. [1] |
| q12 | docs | ✓ | non | 5 | 5 | 10257 ms | 1175 | Après combien de temps d'inactivité l'écran se verrouille-t-il automatiquement ? → L’écran se verrouille automatiquement après **5 minutes** d’inactivité. [1] |
| q13 | docs | ✓ | non | 5 | 5 | 9306 ms | 1156 | Quel est le plafond de remboursement par repas ? → Le plafond de remboursement par repas est de 25 euros. [1] |
| q14 | docs | ✓ | non | 5 | 5 | 9736 ms | 1274 | Quel est le plafond d'hébergement par nuit à Paris ? → Le plafond d’hébergement par nuit à Paris est de **180 euros** [1]. |
| q15 | docs | ✓ | non | 5 | 4 | 9455 ms | 1181 | Quelle part de la complémentaire santé l'entreprise prend-elle en charge ? → L'entreprise prend en charge **60 %** de la cotisation mensuelle de la complémentaire santé. [1] |
| q16 | docs | ✓ | non | 5 | 5 | 15699 ms | 1307 | Quelle est la valeur quotidienne des tickets restaurant et la part prise en charge par l'employeur ? → La valeur quotidienne des tickets restaurant est de **10 €** et l’employeur prend en charge **60 %** de cette valeur… |
| q17 | hors sujet | — | oui | — | — | 12793 ms | 1233 | Quelle est la capitale de l'Australie ? → Je ne sais pas d'après les documents fournis. |
| q18 | hors sujet | — | oui | — | — | 9464 ms | 1132 | Quelle est la recette de la tarte tatin ? → Je ne sais pas d'après les documents fournis. |
| q19 | hors sujet | — | oui | — | — | 9412 ms | 1261 | Quel est le budget marketing prévu pour 2025 ? → Je ne sais pas d'après les documents fournis. |
| q20 | hors sujet | — | oui | — | — | 11121 ms | 1225 | Quel numéro de téléphone faut-il appeler pour joindre le support informatique ? → Je ne sais pas d'après les documents fournis. |
| q21 | hors sujet | — | oui | — | — | 11402 ms | 1258 | Les animaux de compagnie sont-ils autorisés au bureau ? → Je ne sais pas d'après les documents fournis. |
| q22 | hors sujet | — | oui | — | — | 11697 ms | 1265 | Combien de jours de congés les stagiaires ont-ils ? → Je ne sais pas d'après les documents fournis. |

## Reproductibilité

```bash
run_eval.py --config avant,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=false,rerank=false --config hybride,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=true,rerank=false --config hybride_rerank,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=true,rerank=true --generator-model openai/gpt-oss-20b --judge-model qwen/qwen3.8-27b --log-level INFO
```
