from pathlib import Path
from sqlitesearch import TextSearchIndex
from ingest import load_faq_data, build_index

root = Path(__file__).resolve().parent
db_path = root / "faq.db"
if not db_path.is_file():
    raise SystemExit("Exécutez d'abord sqlite_ingest.py.")

SEARCH_ARGS = {
    "filter_dict": {"repository": "ia"},
    "boost_dict": {"question": 2.0},
    "num_results": 4,
}

QUESTIONS = [
    "Quels sont les principaux modules du parcours IA ?",
    "Comment suis-je évalué si je réalise le projet en groupe ?",
    "Quelles sont les grandes parties de la formation ?",
    "Comment fonctionne le function calling ?",
]

# minsearch : téléchargement + index en mémoire
mem_index = build_index(load_faq_data())

# sqlitesearch : lecture du fichier faq.db
sql_index = TextSearchIndex(
    text_fields=["question", "answer", "section"],
    keyword_fields=["repository"],
    db_path=str(db_path),
)

try:
    for question in QUESTIONS:
        mem_ids = [doc["id"] for doc in mem_index.search(question, **SEARCH_ARGS)]
        sql_ids = [doc["id"] for doc in sql_index.search(question, **SEARCH_ARGS)]

        print(f"\n### {question}")
        print("  minsearch    :", mem_ids)
        print("  sqlitesearch :", sql_ids)
        if mem_ids == sql_ids:
            print("  → Résultats identiques, même ordre")
        elif set(mem_ids) == set(sql_ids):
            print("  → Mêmes documents, ordre différent")
        else:
            communs = [i for i in mem_ids if i in sql_ids]
            print("  → Documents différents. En commun :", communs)
finally:
    sql_index.close()