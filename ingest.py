import requests
from minsearch import Index


def load_faq_data():
    url = (
        "https://raw.githubusercontent.com/elomedah/"
        "repo-metadata/refs/heads/main/knowledge_base.json"
    )
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    documents = response.json()

    required_fields = {"id", "repository", "section", "question", "answer", "link"}
    if not isinstance(documents, list) or not documents:
        raise ValueError("Le dataset doit être une liste non vide de documents.")
    for doc in documents:
        if not isinstance(doc, dict) or not required_fields <= doc.keys():
            raise ValueError("Un document ne contient pas les champs attendus.")
        if not all(isinstance(doc[field], str) for field in required_fields):
            raise ValueError("Les champs attendus doivent contenir du texte.")
    return documents


def build_index(documents):
    engine = Index(
        text_fields=["question", "answer", "section"],
        keyword_fields=["repository"],
    )
    engine.fit(documents)
    return engine