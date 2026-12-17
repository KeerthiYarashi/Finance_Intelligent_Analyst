"""Resolve explicitly named files within the current tenant before retrieval."""
import re

_FILE_EXTENSIONS = r'(?:pdf|docx|pptx|jpg|jpeg|png|webp)'


def is_comparison_request(question):
    """Recognize comparison intent, including common transposed spellings."""
    return bool(re.search(r'\b(?:compare|compared|comparing|comparison|comapre|compair|versus|vs)\b', question, re.I))

def requested_filenames(question):
    quoted = re.findall(r'["`\']([^"`\'\n]+\.' + _FILE_EXTENSIONS + r')["`\']', question, re.I)
    plain = re.findall(r'\b[\w][\w.()\-]*\.' + _FILE_EXTENSIONS + r'\b', question, re.I)
    # Do not interpret the last word of a quoted filename as a second file.
    names = quoted + [p for p in plain if not any(q.lower().endswith(p.lower()) for q in quoted)]
    return list(dict.fromkeys(name.lower() for name in names))


def resolve_document_scope(db, workspace_id, company_id, question):
    names = requested_filenames(question)
    if not names:
        return None
    documents = db.find_documents_by_filenames(workspace_id, company_id, names)
    found = {d['source_file'].lower() for d in documents}
    # Naming an anchor file must not exclude an explicitly requested comparison
    # quarter. Ordinary single-document questions retain their exact scope.
    if documents and is_comparison_request(question):
        from orchestration.fiscal_periods import extract_fiscal_periods
        requested = extract_fiscal_periods(question)
        anchored = set().union(*(extract_fiscal_periods(name) for name in names))
        additional = requested - anchored
        if additional:
            extra = db.find_documents_by_periods(workspace_id, company_id, sorted(additional))
            known = {d['document_id'] for d in documents}
            documents = list(documents) + [d for d in extra if d['document_id'] not in known]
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
