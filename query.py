import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from sqlitesearch import TextSearchIndex
from rag_helper import FAQAssistant

root = Path(__file__).resolve().parent
load_dotenv(root / ".env")
db_path = root / "faq.db"
if not db_path.is_file():
    raise SystemExit("Exécutez d'abord sqlite_ingest.py.")

llm_client = OpenAI()
index = TextSearchIndex(
    text_fields=["question", "answer", "section"],
    keyword_fields=["repository"],
    db_path=str(db_path),
)
try:
    assistant = FAQAssistant(
        index=index,
        llm_client=llm_client,
        model=os.environ["OPENAI_MODEL"],
    )
    print(assistant.answer("Quels sont les principaux modules du parcours IA ?")["answer"])
finally:
    index.close()