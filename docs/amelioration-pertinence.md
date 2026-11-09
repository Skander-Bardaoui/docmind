# Amélioration de la pertinence (étape 14)

Ce document compare la recherche vectorielle d'origine à la recherche hybride
(vectoriel + plein texte PostgreSQL) puis au reranking local, sur le jeu
d'évaluation de l'étape 13.

## Dispositif

- Dataset : 22 questions, dont 16 `dans_les_docs` et 6 `hors_sujet`.
- Corpus : 5 documents français.
- Découpage : 800 caractères, chevauchement 120, `k = 6`, seuil cosinus 0,70.
- Embeddings : `intfloat/multilingual-e5-base` (local, 768 dimensions).
- Générateur : `openai/gpt-oss-20b`, température 0.
- Juge : `qwen/qwen3.8-27b`, température 0, pause de 1,5 s et retry sur 429.
- Reranker : `BAAI/bge-reranker-v2-m3`, cross-encoder local, 20 candidats,
  lots de 16.
- RRF : constante `k = 60`, poids identiques pour les deux branches.

Les trois configurations ne diffèrent que par les deux améliorations :

| Configuration | Recherche hybride | Reranking |
|---|---|---|
| avant | non | non |
| hybride | oui | non |
| hybride + rerank | oui | oui |

Rapport complet : `evaluation/results/eval-20261109-081711.md` et
`.json` (copie courante dans `latest.md` / `latest.json`).

## Résultats avant / après

| Métrique | Avant (vectoriel) | Hybride | Hybride + rerank | Écart après |
|---|---:|---:|---:|---:|
| Recall@1 | 93,75 % (15/16) | 93,75 % (15/16) | **100 % (16/16)** | +6,25 pts |
| Recall@3 | 100 % | 100 % | 100 % | 0 |
| Recall@6 | 100 % | 100 % | 100 % | 0 |
| Fidélité moyenne (/5) | 4,94 | 5,00 | 5,00 | +0,06 |
| Pertinence moyenne (/5) | 4,88 | 4,88 | 4,88 | 0 |
| Refus corrects hors sujet | 100 % | 100 % | 100 % | 0 |
| Faux refus | 0 % | 0 % | 0 % | 0 |
| Latence moyenne | 1 909 ms | 6 147 ms | 10 487 ms | +8 578 ms |
| Latence p95 | 3 142 ms | 9 024 ms | 14 926 ms | +11 784 ms |
| Tokens de génération / question | 1 190 | 1 191 | 1 224 | +34 |

La latence couvre la recherche (embedding, SQL, fusion, rerank local) et l'appel
de génération, hors pauses volontaires et backoff de limitation de débit. Elle
inclut donc la variabilité des files d'attente Groq : à titre d'exemple, une
question de la configuration « avant » a pris 8,5 s et une de la configuration
« hybride » 18,8 s. Le surcoût propre au rerank CPU n'est pas isolé par ce
chronométrage.

## Analyse

### Recall

Sur ce corpus, le bon chunk est déjà présent dans le top 6 dans les trois
configurations : le Recall@3 et le Recall@6 restent à 100 %. L'hybridation seule
ne modifie donc pas le rappel mesuré. Le gain apparaît sur l'ordre : pour q12
(« Après combien de temps d'inactivité l'écran se verrouille-t-il ? »), le chunk
attendu est 2e avec la recherche vectorielle et avec la fusion RRF, puis 1er
après reranking. C'est la seule question qui manquait le Recall@1, d'où le
passage de 93,75 % à 100 %.

Ce résultat s'explique par la nature du dataset : une seule preuve pertinente
par question, dans un corpus de 11 chunks. La fusion lexicale apporte surtout
une robustesse sur les termes exacts et les sigles ; elle ne peut pas déplacer
un chunk déjà bien classé par similarité. Le cross-encoder, qui compare
directement la question et chaque passage, corrige en revanche les cas où le
vecteur global est trompé par un vocabulaire proche.

### Fidélité et pertinence

La fidélité passe de 4,94 à 5,00 (+0,06) et la pertinence reste à 4,88. Ce gain
de fidélité doit être interprété avec prudence : pour q01, la réponse générée
est identique dans les trois configurations, mais le juge lui attribue 4 en
« avant » et 5 après. L'écart est donc dans le bruit du juge, pas une preuve
d'une meilleure fidélité factuelle. La conclusion défendable est l'absence de
régression : les réponses restent ancrées dans les extraits, sans baisse de
pertinence.

Les refus restent parfaits : 100 % des questions hors sujet déclenchent
« Je ne sais pas d'après les documents fournis. », et aucun faux refus
n'apparaît. L'hybridation n'introduit donc pas de faux positifs lexicaux sur ce
jeu.

### Coût

Le rerank ajoute 20 paires question/passage à scorer sur CPU et environ
34 tokens de génération par question (contexte légèrement différent). La
latence observée augmente nettement, mais la mesure est bruitée par Groq ; le
coût déterministe est le chargement unique du cross-encoder puis son inférence
locale. L'hybridation ajoute une requête `tsvector` indexée par GIN et la fusion
RRF, négligeable devant la génération à cette échelle.

## Conclusion

Le reranking est l'amélioration qui apporte un gain mesurable : **Recall@1 de
93,75 % à 100 %**, sans dégrader le rappel, la fidélité, la pertinence ni les
refus. La recherche hybride seule ne change pas les métriques sur ce petit
corpus, mais elle conserve 100 % de rappel, reste sans régression et apporte une
couverture lexicale complémentaire ; elle est donc conservée par défaut.

Les deux améliorations sont activées par défaut. Si la latence devient
critique, `RERANK_ENABLED=false` supprime le coût du cross-encoder tout en
gardant l'hybridation ; `HYBRID_SEARCH_ENABLED=false` revient au comportement
vectoriel de l'étape 13. Variables disponibles : `HYBRID_SEARCH_ENABLED`,
`HYBRID_CANDIDATE_LIMIT`, `RRF_K`, `RERANK_ENABLED`, `RERANK_MODEL`,
`RERANK_CANDIDATES`, `RERANK_BATCH_SIZE`.

Limites : corpus et dataset réduits, une seule exécution par configuration,
variance du juge LLM et latence dominée par les appels Groq. Une validation sur
un corpus plus large et plusieurs passages pertinents par question est
nécessaire pour confirmer le gain du Recall@k au-delà du Recall@1.

## Reproduire

```bash
docker compose exec backend python /evaluation/run_eval.py \
  --config "avant,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=false,rerank=false" \
  --config "hybride,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=true,rerank=false" \
  --config "hybride_rerank,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=true,rerank=true" \
  --generator-model openai/gpt-oss-20b \
  --judge-model qwen/qwen3.8-27b
```

Sous Git Bash, préfixer par `MSYS_NO_PATHCONV=1` pour éviter la conversion des
chemins absolus passés au conteneur.
