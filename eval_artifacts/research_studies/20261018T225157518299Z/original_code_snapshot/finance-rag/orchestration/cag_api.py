"""API-only CAG adaptation using provider-managed reusable prompt computation.

Groq documentation: https://console.groq.com/docs/prompt-caching
The provider controls eviction/reuse. Never infer a KV hit from a Python cache.
"""
import hashlib
import json
import os
import re
import time
import tempfile
from pathlib import Path

from orchestration.cag import build_corpus, SYSTEM, CAGUnavailable, CAGCapacityError

API_TEMPLATE_VERSION = 'financial-cag-groq-prefix-v1'
SUPPORTED_MODELS = {'openai/gpt-oss-20b', 'openai/gpt-oss-120b'}


def count_tokens(text):
    """Count ordinary GPT-OSS text; reserve separate overhead for chat framing."""
    try:
        import tiktoken
        # Never trigger tiktoken's unbounded implicit network download in a chat.
        url = 'https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken'
        cache_dir = os.getenv('TIKTOKEN_CACHE_DIR', os.getenv('DATA_GYM_CACHE_DIR',
                              str(Path(tempfile.gettempdir()) / 'data-gym-cache')))
        path = Path(cache_dir) / hashlib.sha1(url.encode()).hexdigest()
        if not cache_dir or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != '446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d':
            return len(text.encode('utf-8')), 'utf8_byte_upper_bound'
        return len(tiktoken.get_encoding('o200k_base').encode(text, disallowed_special=())), 'o200k_base'
    except (ImportError, OSError, ValueError, RuntimeError):
        # Conservative upper bound if tokenizer assets are unavailable offline.
        return len(text.encode('utf-8')), 'utf8_byte_upper_bound'


class GroqCAGEngine:
    def __init__(self, db, client=None, model=None, token_counter=None):
        self.db = db
        self.client = client
        self.model = model or os.getenv('CAG_API_MODEL', 'openai/gpt-oss-20b')
        self.token_counter = token_counter or count_tokens
        self.context_limit = min(int(os.getenv('CAG_API_CONTEXT_TOKENS', '131072')), 131072)
        self.max_tokens = int(os.getenv('CAG_API_MAX_OUTPUT_TOKENS', '1000'))

    def answer(self, question, workspace_id, company_id, analysis, history=''):
        started = time.perf_counter()
        if self.model not in SUPPORTED_MODELS:
            raise CAGUnavailable('The configured API CAG model is not documented to support prompt caching. '
                                 'Use openai/gpt-oss-20b or openai/gpt-oss-120b.')
        if self.context_limit <= 0 or self.max_tokens <= 0 or self.max_tokens >= self.context_limit:
            raise CAGUnavailable('Invalid API CAG context/output configuration.')
        ids = analysis.get('document_ids')
        if ids == []:
            raise CAGUnavailable('No requested documents were resolved.')
        records = self.db.get_cag_evidence(workspace_id, company_id, ids)
        context, sources = build_corpus(records)
        # Tenant/corpus identity and all document content are static and placed first.
        fingerprint = hashlib.sha256(json.dumps([
            workspace_id, company_id, sorted(ids) if ids is not None else None,
            self.model, API_TEMPLATE_VERSION, context,
            sorted((r['evidence_id'], r.get('source_hash') or '') for r in records),
        ], ensure_ascii=False).encode()).hexdigest()
        system = (SYSTEM + '\nKnowledge scope: ' + fingerprint + '\n\nFINANCIAL EVIDENCE:\n'
                  + context)
        user = ('Conversation context:\n' + history + '\n\n' if history else '') + question
        prefix_tokens, tokenizer = self.token_counter(system)
        question_tokens, _ = self.token_counter(user)
        # GPT-OSS uses the o200k text vocabulary; reserve ample Harmony/chat overhead.
        required = prefix_tokens + question_tokens + self.max_tokens + 256
        if required >= self.context_limit:
            raise CAGCapacityError(f'Complete API CAG scope needs approximately {required} tokens '
                                   f'including output/framing; limit is {self.context_limit}. '
                                   'No documents were truncated.')
        if self.client is None:
            if not os.getenv('GROQ_API_KEY'):
                raise CAGUnavailable('GROQ_API_KEY is required for API CAG.')
            from groq import Groq
            self.client = Groq(timeout=60.0, max_retries=0)
        request_started = time.perf_counter()
        try:
            response = self.client.chat.completions.create(
                model=self.model, messages=[{'role': 'system', 'content': system},
                                           {'role': 'user', 'content': user}],
                temperature=0, seed=42, reasoning_effort='low', include_reasoning=False,
                max_completion_tokens=self.max_tokens, stream=False)
        except Exception as exc:
            from orchestration.usage_tracking import record_api_usage
            record_api_usage({}, 'groq', self.model, time.perf_counter() - request_started, 'error')
            # Do not expose raw SDK request/response objects or credentials.
            status = getattr(exc, 'status_code', None)
            body = getattr(exc, 'body', None)
            error = body.get('error', {}) if isinstance(body, dict) else {}
            message = error.get('message', '') if isinstance(error, dict) else ''
            limit = re.search(r'\bLimit\s*:?\s*(\d+(?:,\d{3})*)', message, re.I)
            requested = re.search(r'\bRequested\s*:?\s*(\d+(?:,\d{3})*)', message, re.I)
            if status == 413 and 'tokens per minute' in message.lower() and limit and requested:
                raise CAGCapacityError(
                    'The complete CAG request exceeds the provider account token-per-minute budget: '
                    f"limit={limit[1]}, requested={requested[1]}. No documents were truncated."
                ) from exc
            raise CAGUnavailable(f'API CAG request failed ({status or type(exc).__name__}). '
                                 'Check model access, token quota and network availability.') from exc
        usage = response.usage.model_dump() if response.usage else {}
        from orchestration.usage_tracking import record_api_usage
        record_api_usage(usage, 'groq', self.model, time.perf_counter() - request_started)
        details = usage.get('prompt_tokens_details') or {}
        cached_tokens = details.get('cached_tokens')
        hit = cached_tokens > 0 if isinstance(cached_tokens, (int, float)) else None
        answer = response.choices[0].message.content or ''
        if not answer.strip():
            raise CAGUnavailable('API CAG returned no answer text; check completion-token limits.')
        metadata = {
            'mode': 'cag', 'backend': 'groq_prompt_cache', 'provider': 'groq', 'model': self.model,
            'cache_control': 'provider_managed', 'kv_cache_hit': hit, 'cached_tokens': cached_tokens,
            'cached_input_fraction': cached_tokens / usage['prompt_tokens']
                if isinstance(cached_tokens, (int, float)) and usage.get('prompt_tokens') else None,
            'cache_verification': 'provider_usage' if cached_tokens is not None else 'unreported',
            'corpus_hash': fingerprint, 'template_version': API_TEMPLATE_VERSION,
            'scope_document_ids': sorted({s['document_id'] for s in sources}),
            'evidence_records': len(sources), 'prefix_tokens_estimate': prefix_tokens,
            'question_tokens_estimate': question_tokens, 'token_counter': tokenizer,
            'usage': usage, 'finish_reason': response.choices[0].finish_reason,
            'provider_prompt_seconds': usage.get('prompt_time'),
            'provider_completion_seconds': usage.get('completion_time'),
            'api_wall_seconds': time.perf_counter() - request_started,
            'total_seconds': time.perf_counter() - started,
            'retrieval_used': False, 'answer_cache_used': False, 'corpus_truncated': False,
            'calculator_used': False, 'local_llm_used': False,
            'generation_config': {'context_tokens': self.context_limit, 'max_output_tokens': self.max_tokens,
                                  'temperature': 0, 'seed': 42, 'reasoning_effort': 'low'},
        }
        return {'answer': answer.strip(), 'context': context, 'sources': sources, 'cag': metadata}
