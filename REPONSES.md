# Réponses aux exercices – Parcours RAG

### Réponses – 3.1.3

**Pourquoi aucun téléchargement dans query.py ?**
Les fiches ont été récupérées, filtrées (dépôt ia) et écrites une seule fois dans faq.db par sqlite_ingest.py. L'index est persistent : il reste sur le disque après l'arrêt du programme. query.py ne fait qu'ouvrir ce fichier ; il n'appelle jamais load_faq_data().

**Comparaison minsearch / sqlitesearch (top-4)**
- La 1ʳᵉ position est identique sur les 4 questions testées.
- Les positions 2 à 4 diffèrent (ex. function calling : une seule fiche en commun).
- Sur l'évaluation en groupe, sqlitesearch classe ia-018 en 2ᵉ (au lieu de 3ᵉ) et écarte ia-026, hors sujet.
- Sur la reformulation, aucun des deux ne retrouve ia-002 : les deux restent des recherches lexicales.

**Conclusion** : une interface identique (search, filter_dict, boost_dict, num_results) permet de remplacer le moteur sans modifier FAQAssistant, mais pas d'obtenir le même ranking. Le calcul du score et le découpage du texte diffèrent d'un moteur à l'autre. Changer de moteur change les documents transmis au LLM, donc potentiellement la réponse : il faut réévaluer après chaque changement.

## 3.1.4 – Expérience : formulation du prompt

**Protocole** : V1 (INSTRUCTIONS actuelles) contre V2 (+ « combinez les documents qui se complètent » + « ignorez les documents hors sujet »). Mêmes questions, mêmes fiches transmises (une seule recherche sqlitesearch par question), même modèle.

| Question | Attendu | V1 | V2 |
|---|---|---|---|
| Évaluation en groupe | ia-018 + ia-019 | ✅ les deux | ❌ ia-018 manquante |
| Modules du parcours | ia-002 | ✅ | ✅ |
| Date de l'examen | abstention | ✅ | ✅ |
| Tokens moyens (entrée/sortie) | – | 557 / 128 | 592 / 127 |

**Observations**
- Sur un seul essai, la V2 n'améliore pas les réponses et coûte un peu plus de tokens.
- La V1 a réussi ici alors qu'elle avait échoué en partie 7. Entre les deux, le moteur a changé (minsearch → sqlitesearch) et ia-018 est passée de la 3ᵉ à la 2ᵉ place : l'échec initial venait peut-être du ranking plutôt que du prompt.
- Le LLM n'est pas déterministe : un essai unique ne permet pas de conclure. Il faut répéter chaque version et comparer des taux de réussite.
- La métrique « id cités » est imparfaite : un id peut être mentionné comme « consulté » sans étayer la réponse. Il faut relire les réponses.
- L'abstention fonctionne dans les deux versions.

**Conclusion** : pas d'amélioration démontrée de la V2. Prochaine étape : répéter l'expérience (REPEATS = 5) avant de décider.

