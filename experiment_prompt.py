import os
import re
import json
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from sqlitesearch import TextSearchIndex
from rag_helper import INSTRUCTIONS, build_prompt

REPEATS = 5   # nombre d'essais par version et par question

root = Path(__file__).resolve().parent
load_dotenv(root / ".env")
db_path = root / "faq.db"
if not db_path.is_file():
    raise SystemExit("Exécutez d'abord sqlite_ingest.py.")

# --- Les deux versions du prompt (seul élément qui varie) ---
INSTRUCTIONS_V1 = INSTRUCTIONS

INSTRUCTIONS_V2 = INSTRUCTIONS + """
Utilisez toutes les informations pertinentes des documents : si plusieurs documents se complètent, combinez-les dans la réponse.
Ignorez les documents qui ne concernent pas la demande."""

VERSIONS = {"V1": INSTRUCTIONS_V1, "V2": INSTRUCTIONS_V2}

# --- Questions de test et résultat attendu ---
TESTS = [
    {
        "question": "Comment suis-je évalué si je réalise le projet en groupe ?",
        "expected_ids": ["ia-018", "ia-019"],
    },
    {
        "question": "Quels sont les principaux modules du parcours IA ?",
        "expected_ids": ["ia-002"],
    },
    {
        "question": "Quelle est la date de l'examen ?",
        "expected_ids": [],  # aucune fiche ne contient l'info : le modèle doit s'abstenir
    },
]

ABSTENTION_PATTERN = re.compile(r"ne permettent pas de répondre", re.IGNORECASE)

SEARCH_ARGS = {
    "filter_dict": {"repository": "ia"},
    "boost_dict": {"question": 2.0},
    "num_results": 4,
}

model = os.environ["OPENAI_MODEL"]
llm_client = OpenAI()
index = TextSearchIndex(
    text_fields=["question", "answer", "section"],
    keyword_fields=["repository"],
    db_path=str(db_path),
)

results = []
try:
    for test in TESTS:
        question = test["question"]
        # Une seule recherche : toutes les versions et tous les essais reçoivent les mêmes fiches
        documents = index.search(question, **SEARCH_ARGS)
        retrieved_ids = [doc["id"] for doc in documents]
        prompt = build_prompt(question, documents)

        print("=" * 80)
        print("QUESTION :", question)
        print("Fiches transmises :", retrieved_ids)
        print("Fiches attendues  :", test["expected_ids"] or "aucune (abstention attendue)")

        for version, instructions in VERSIONS.items():
            for run in range(1, REPEATS + 1):
                response = llm_client.responses.create(
                    model=model,
                    instructions=instructions,
                    input=prompt,
                )
                answer = response.output_text
                cited_ids = sorted(set(re.findall(r"ia-\d{3}", answer)))
                missing = [i for i in test["expected_ids"] if i not in cited_ids]

                # Réussite : toutes les fiches attendues citées,
                # ou, si aucune n'est attendue, une abstention explicite
                if test["expected_ids"]:
                    success = not missing
                else:
                    success = bool(ABSTENTION_PATTERN.search(answer))

                print(f"\n--- {version} – essai {run}/{REPEATS} ---")
                print(answer)
                print(f"\n  Fiches citées        : {cited_ids}")
                print(f"  Attendues manquantes : {missing or 'aucune'}")
                print(f"  Réussite             : {'✅' if success else '❌'}")
                print(f"  Tokens : entrée={response.usage.input_tokens}, sortie={response.usage.output_tokens}")

                results.append({
                    "question": question,
                    "version": version,
                    "run": run,
                    "retrieved_ids": retrieved_ids,
                    "expected_ids": test["expected_ids"],
                    "cited_ids": cited_ids,
                    "missing_ids": missing,
                    "success": success,
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                    "answer": answer,
                })
        print()
finally:
    index.close()

# --- Résumé : taux de réussite et tokens moyens ---
print("=" * 80)
print(f"RÉSUMÉ ({REPEATS} essais par version et par question)\n")
for test in TESTS:
    print("Question :", test["question"])
    for version in VERSIONS:
        runs = [r for r in results if r["question"] == test["question"] and r["version"] == version]
        successes = sum(r["success"] for r in runs)
        avg_in = sum(r["input_tokens"] for r in runs) / len(runs)
        avg_out = sum(r["output_tokens"] for r in runs) / len(runs)
        print(f"  {version} : {successes}/{len(runs)} réussites | "
              f"tokens moyens entrée={avg_in:.0f}, sortie={avg_out:.0f}")
    print()

# Sauvegarde des résultats pour garder une trace de l'expérience
output = root / "experiment_prompt_repeats.json"
output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print("Résultats enregistrés dans", output.name)