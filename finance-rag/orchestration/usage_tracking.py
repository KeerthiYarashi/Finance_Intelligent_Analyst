"""Request-local usage receipts. Missing provider usage is unknown, never zero."""
import contextlib
import contextvars
import threading
import time

_active = contextvars.ContextVar('financial_rag_usage', default=None)
_stage = contextvars.ContextVar('financial_rag_stage', default='unspecified')


def normalize_usage(response):
    data = getattr(response, 'usage_metadata', None)
    if not isinstance(data, dict) or not data:
        meta = getattr(response, 'response_metadata', None)
        data = (meta.get('token_usage') or meta.get('usage')) if isinstance(meta, dict) else None
    if not isinstance(data, dict):
        return {'input_tokens': None, 'output_tokens': None, 'cached_input_tokens': None}
    def integer(*keys):
        for key in keys:
            value = data.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                return value
        return None
    details = data.get('input_token_details') or data.get('prompt_tokens_details') or {}
    cached = details.get('cache_read', details.get('cached_tokens')) if isinstance(details, dict) else None
    # Some adapters expose totals in usage_metadata but retain cache details only
    # in the provider receipt. Preserve an absent receipt as unknown, not zero.
    if cached is None:
        meta = getattr(response, 'response_metadata', None) or {}
        raw = meta.get('token_usage') or meta.get('usage') or {}
        raw_details = raw.get('prompt_tokens_details') or {} if isinstance(raw, dict) else {}
        cached = raw_details.get('cached_tokens') if isinstance(raw_details, dict) else None
    return {'input_tokens': integer('input_tokens', 'prompt_tokens'),
            'output_tokens': integer('output_tokens', 'completion_tokens'),
            'cached_input_tokens': cached if isinstance(cached, int) and cached >= 0 else None}


class UsageLedger:
    def __init__(self):
        self.started = time.perf_counter()
        self.calls = []
        self._lock = threading.Lock()

    def record(self, **record):
        with self._lock:
            self.calls.append(record)

    def summary(self):
        with self._lock:
            calls = [dict(c) for c in self.calls]
        complete = all(c.get('status') == 'success' and c.get('input_tokens') is not None
                       and c.get('output_tokens') is not None for c in calls)
        return {'calls': calls, 'api_attempts': len(calls), 'token_usage_complete': complete,
                'cached_input_tokens': sum(c['cached_input_tokens'] for c in calls)
                    if complete and all(c.get('cached_input_tokens') is not None for c in calls) else None,
                'input_tokens': sum(c['input_tokens'] for c in calls) if complete else None,
                'output_tokens': sum(c['output_tokens'] for c in calls) if complete else None,
                'wall_seconds': time.perf_counter() - self.started,
                'cost_usd': None, 'cost_status': 'requires_versioned_price_schedule'}


@contextlib.contextmanager
def usage_scope(ledger, stage):
    token, label = _active.set(ledger), _stage.set(stage)
    try:
        yield
    finally:
        _stage.reset(label)
        _active.reset(token)


def _receipt(response, provider, model, started, status):
    ledger = _active.get()
    if ledger is not None:
        ledger.record(stage=_stage.get(), provider=provider if isinstance(provider, str) else None,
                      model=model if isinstance(model, str) else None, status=status,
                      seconds=time.perf_counter() - started, **normalize_usage(response))


def tracked_invoke(invoker, prompt, *, provider=None, model=None):
    started = time.perf_counter()
    try:
        response = invoker.invoke(prompt)
    except Exception:
        _receipt(None, provider, model, started, 'error')
        raise
    _receipt(response, provider, model, started, 'success')
    return response


def tracked_stream(invoker, prompt, *, provider=None, model=None):
    started, last, status = time.perf_counter(), None, 'cancelled'
    try:
        for chunk in invoker.stream(prompt):
            if normalize_usage(chunk)['input_tokens'] is not None:
                last = chunk
            yield chunk
        status = 'success'
    except Exception:
        status = 'error'
        raise
    finally:
        _receipt(last, provider, model, started, status)


def record_api_usage(usage, provider, model, seconds, status='success'):
    """Direct SDK calls (API CAG) share the same ledger as LangChain calls."""
    from types import SimpleNamespace
    _receipt(SimpleNamespace(response_metadata={'usage': usage}), provider, model,
             time.perf_counter() - seconds, status)
