"""Resolve explicitly named files within the current tenant before retrieval."""
import re


def requested_filenames(question):
    quoted = re.findall(r'["`\']([^"`\'\n]+\.(?:pdf|docx|pptx))["`\']', question, re.I)
    plain = re.findall(r'\b[\w][\w.()\-]*\.(?:pdf|docx|pptx)\b', question, re.I)
    # Do not interpret the last word of a quoted filename as a second file.
    names = quoted + [p for p in plain if not any(q.lower().endswith(p.lower()) for q in quoted)]
    return list(dict.fromkeys(name.lower() for name in names))


def resolve_document_scope(db, workspace_id, company_id, question):
    names = requested_filenames(question)
    if not names:
        return None
    documents = db.find_documents_by_filenames(workspace_id, company_id, names)
    found = {d['source_file'].lower() for d in documents}
    return {
        'filenames': names,
        'document_ids': [d['document_id'] for d in documents],
        'missing': [name for name in names if name not in found],
    }


def filter_document_scope(chunks, analysis):
    ids = analysis.get('document_ids')
    if ids is None:
        return chunks
    return [c for c in chunks if c.get('document_id') in ids]
