import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Document


def terms(text: str) -> set[str]:
    return set(re.findall(r"[^\W_]{3,}", text.casefold())) - {
        "what", "how", "the", "our", "about", "does", "and", "for", "with", "can", "you",
        "tell", "please", "was", "wie", "ist", "und", "über", "eine", "der", "die", "das",
    }


def retrieve(db: Session, company_id: int, question: str) -> list[dict]:
    query = terms(question)
    if not query:
        return []
    documents = db.execute(select(Document.id, Document.filename, Document.extracted_text).where(
        Document.company_id == company_id, Document.extraction_status == "extracted"
    ))
    matches = []
    for document_id, title, content in documents:
        normalized = " ".join(content.split())
        for offset in range(0, len(normalized), 740):
            excerpt = normalized[offset:offset + 900]
            overlap = query & terms(excerpt)
            if overlap:
                score = len(overlap) * 2 + len(query & terms(title))
                matches.append((score, document_id, offset, title, excerpt))
    matches.sort(key=lambda match: (-match[0], match[1], match[2]))
    return [{"id": f"D{doc_id}-{offset}", "title": title, "excerpt": excerpt}
            for _, doc_id, offset, title, excerpt in matches[:5]]
