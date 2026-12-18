import os
import json
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from sqlitesearch import TextSearchIndex
from ingest import load_faq_data
from rag_helper import INSTRUCTIONS, build_prompt

root = Path(__file__).resolve().parent
load_dotenv(root / ".env")
old_db = root / "faq.db"
new_db = root / "faq_v2.db"
extra_path = root / "extra_docs.json"

REQUIRED_FIELDS = {"id", "repository", "section", "question", "answer", "link"}
SEARCH_ARGS = {
    "filter_dict": {"repository": "ia"},
    "boost_dict": {"question": 2.0},
    "num_results": 4,
}

TESTS = [
    # Nouvelles questions : couvertes uniquement par la nouvelle source
    {"type": "nouvelle", "question": "Quelles bibliothèques Python faut-il installer pour le premier RAG ?", "expected": ["ia-101"]},
    {"type": "nouvelle", "question": "Quel modèle OpenAI est utilisé dans le module RAG ?", "expected": ["ia-102"]},
    {"type": "nouvelle", "question": "Quelle est la différence entre le filtre et le boosting ?", "expected": ["ia-103"]},
    # Non-régression : doivent toujours fonctionner après l'ajout
    {"type": "non-régression", "question": "Quels sont les principaux modules du parcours IA ?", "expected": ["ia-002"]},
    {"type": "non-régression", "question": "Comment suis-je évalué si je réalise le projet en groupe ?", "expected": ["ia-018", "ia-019"]},
]


def open_index(path):
    return TextSearchIndex(
        text_fields=["question", "answer", "section"],
        keyword_fields=["repository"],
        db_path=str(path),
    )


def load_extra_docs():
    if not extra_path.is_file():
        raise SystemExit("Créez d'abord extra_docs.json.")
    docs = json.loads(extra_path.read_text(encoding="utf-8"))
    for doc in docs:
        if not REQUIRED_FIELDS <= doc.keys():
            raise SystemExit(f"Fiche incomplète : {doc.get('id', '?')}")
        if doc["repository"] != "ia":
            raise SystemExit(f"La fiche {doc['id']} doit avoir repository = 'ia'.")
    return docs


def build_v2():
    """Crée faq_v2.db = fiches officielles ia + nouvelle source (une seule fois)."""
    if new_db.exists():
        print("faq_v2.db existe déjà : réutilisée.\n")
        return
    base = [doc for doc in load_faq_data() if doc["repository"] == "ia"]
    extra = load_extra_docs()
    all_docs = base + extra
    ids = [doc["id"] for doc in all_docs]
    if len(ids) != len(set(ids)):
        raise SystemExit("Identifiants en double entre la base et extra_docs.json.")

    index = open_index(new_db)
    try:
        for doc in all_docs:
            index.add(doc)
        print(f"faq_v2.db créée : {index.count()} documents ({len(base)} officiels + {len(extra)} ajoutés)\n")
    finally:
        index.close()


if not old_db.is_file():
    raise SystemExit("Exécutez d'abord sqlite_ingest.py.")
build_v2()

# --- 1. Comparaison de la recherche (gratuit, sans LLM) ---
print("=" * 80)
print("1. RECHERCHE : top-4 avant / après l'ajout de la source\n")
old_index = open_index(old_db)
new_index = open_index(new_db)
retrieval = []
try:
    for test in TESTS:
        old_ids = [d["id"] for d in old_index.search(test["question"], **SEARCH_ARGS)]
        new_docs = new_index.search(test["question"], **SEARCH_ARGS)
        new_ids = [d["id"] for d in new_docs]
        found_before = all(i in old_ids for i in test["expected"])
        found_after = all(i in new_ids for i in test["expected"])

        print(f"[{test['type']}] {test['question']}")
        print(f"  attendues : {test['expected']}")
        print(f"  avant     : {old_ids}  → {'✅' if found_before else '❌'}")
        print(f"  après     : {new_ids}  → {'✅' if found_after else '❌'}\n")
        retrieval.append({**test, "before": old_ids, "after": new_ids,
                          "found_before": found_before, "found_after": found_after,
                          "new_docs": new_docs})
finally:
    old_index.close()
    new_index.close()

# --- 2. Réponses du RAG sur les nouvelles questions (avant / après) ---
print("=" * 80)
print("2. RÉPONSES DU RAG sur les nouvelles questions\n")
llm_client = OpenAI()
model = os.environ["OPENAI_MODEL"]
old_index = open_index(old_db)
try:
    for r in [r for r in retrieval if r["type"] == "nouvelle"]:
        print("QUESTION :", r["question"])
        for label, docs in [("AVANT", old_index.search(r["question"], **SEARCH_ARGS)),
                            ("APRÈS", r["new_docs"])]:
            response = llm_client.responses.create(
                model=model,
                instructions=INSTRUCTIONS,
                input=build_prompt(r["question"], docs),
            )
            print(f"\n--- {label} (fiches : {[d['id'] for d in docs]}) ---")
            print(response.output_text)
        print("\n" + "-" * 80)
finally:
    old_index.close()

# --- 3. Résumé ---
print("=" * 80)
print("RÉSUMÉ (recherche : fiche(s) attendue(s) dans le top-4)\n")
for kind in ("nouvelle", "non-régression"):
    rows = [r for r in retrieval if r["type"] == kind]
    before = sum(r["found_before"] for r in rows)
    after = sum(r["found_after"] for r in rows)
    print(f"  Questions {kind:<15} : avant {before}/{len(rows)}  →  après {after}/{len(rows)}")