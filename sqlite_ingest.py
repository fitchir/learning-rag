from pathlib import Path
from sqlitesearch import TextSearchIndex
from ingest import load_faq_data

db_path = Path(__file__).resolve().parent / "faq.db"
if db_path.exists():
    raise SystemExit("faq.db existe déjà. Choisissez un nouveau fichier pour réindexer.")

documents = [
    doc for doc in load_faq_data()
    if doc["repository"] == "ia"
]
if not documents:
    raise SystemExit("Aucun document pour ce cours : index non créé.")

index = TextSearchIndex(
    text_fields=["question", "answer", "section"],
    keyword_fields=["repository"],
    db_path=str(db_path),
)
try:
    for doc in documents:
        index.add(doc)
    print("Documents indexés :", index.count())
finally:
    index.close()