"""Read-only corpus guards, matched context limits and explicit quota pacing."""
import copy
import math
import re
import threading
import time
from orchestration.context_builder import ContextBuilder
from orchestration.usage_tracking import normalize_usage
from evaluation.research.hirec_api import pack


class FrozenStorage:
    def __init__(self, db, frozen):
        self.db,self.frozen=db,frozen
        self.chunks={r['chunk_id']:r for r in frozen['chunks']}
    def _scope(self,ws,co):
        if (ws,co)!=('workspace_default','microsoft'):raise ValueError('Out-of-scope tenant')
    def check(self,rows):
        for row in rows:
            reference=self.chunks.get(row.get('chunk_id'))
            if not reference or any(reference.get(k)!=row.get(k) for k in ('document_id','content','evidence_ids')):
                raise RuntimeError('Frozen source identity/content changed')
        return rows
    def search_chunks(self,**kwargs):
        self._scope(kwargs['workspace_id'],kwargs['company_id'])
        return self.check(self.db.search_chunks(**kwargs))
    def get_all_chunks(self,workspace_id,company_id,document_ids=None):
        self._scope(workspace_id,company_id)
        return copy.deepcopy([c for c in self.chunks.values() if not document_ids or c['document_id'] in document_ids])
    def get_chunks_by_evidence_ids(self,workspace_id,company_id,evidence_ids):
        self._scope(workspace_id,company_id)
        return self.check(self.db.get_chunks_by_evidence_ids(workspace_id,company_id,evidence_ids))
    def find_documents_by_filenames(self,workspace_id,company_id,names):
        self._scope(workspace_id,company_id)
        return [d for d in self.frozen['documents'] if d['source_file'].lower() in names]


class GuardedGraphClient:
    def __init__(self,client,rows):
        self.client=client
        self.allowed={(r['fact']['metric'],r['fact']['period'],r['evidence_id'],r['document_id']) for r in rows}
    def is_available(self):return self.client.is_available()
    def execute_query(self,query,parameters):
        if (parameters.get('ws'),parameters.get('co'))!=('workspace_default','microsoft'):
            raise ValueError('Out-of-scope graph query')
        with self.client.driver.session() as session:
            rows=session.run(query,parameters).data()
        if any((r['metric'],r['period'],r['evidence_id'],r['document_id']) not in self.allowed for r in rows):
            raise RuntimeError('Frozen graph content changed')
        return rows


class DisabledGraph:
    def retrieve(self,*args,**kwargs):return []


class BudgetedContextBuilder(ContextBuilder):
    def __init__(self,max_chars=10000,max_sources=8):
        self.max_chars,self.max_sources=max_chars,max_sources
    def unique_chunks(self,chunks):
        return pack(chunks,self.max_chars,self.max_sources)


class QuotaPacer:
    """Conservative shared input-token window; estimates are not billed usage."""
    def __init__(self,limit=6000,window=62,clock=time.monotonic,sleep=time.sleep):
        self.limit,self.window,self.clock,self.sleep=limit,window,clock,sleep
        self.events=[];self.wait_seconds=0.;self.lock=threading.Lock()
    def invoke(self,model,prompt):
        text=prompt.to_string() if hasattr(prompt,'to_string') else str(prompt)
        estimate=min(self.limit,math.ceil(len(text)/2)+100)
        with self.lock:
            while True:
                now=self.clock()
                self.events=[(t,n) for t,n in self.events if now-t<self.window]
                if not self.events or sum(n for t,n in self.events)+estimate<=self.limit:break
                delay=min(5.,max(.05,self.events[0][0]+self.window-now))
                before=self.clock();self.sleep(delay);self.wait_seconds+=self.clock()-before
            try:
                response=model.invoke(prompt)
            except Exception:
                self.events.append((self.clock(),estimate));raise
            actual=normalize_usage(response)['input_tokens']
            self.events.append((self.clock(),actual if actual is not None else estimate))
            return response


class PacedModel:
    def __init__(self,model,pacer):self.model,self.pacer=model,pacer
    def bind(self,**kwargs):return PacedModel(self.model.bind(**kwargs),self.pacer)
    def invoke(self,prompt):return self.pacer.invoke(self.model,prompt)
