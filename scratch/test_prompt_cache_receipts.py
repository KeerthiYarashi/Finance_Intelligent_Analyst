import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'finance-rag'))
from orchestration.usage_tracking import normalize_usage, UsageLedger

class CacheReceiptTests(unittest.TestCase):
    def test_provider_cache_details_survive_adapter_totals(self):
        response=SimpleNamespace(usage_metadata={'input_tokens':1000,'output_tokens':20},
            response_metadata={'token_usage':{'prompt_tokens_details':{'cached_tokens':768}}})
        self.assertEqual(normalize_usage(response)['cached_input_tokens'],768)

    def test_missing_receipt_remains_unknown(self):
        response=SimpleNamespace(usage_metadata={'input_tokens':1000,'output_tokens':20})
        self.assertIsNone(normalize_usage(response)['cached_input_tokens'])

    def test_ledger_requires_complete_cache_receipts(self):
        ledger=UsageLedger()
        ledger.record(status='success',input_tokens=1000,output_tokens=20,cached_input_tokens=768)
        self.assertEqual(ledger.summary()['cached_input_tokens'],768)
        ledger.record(status='success',input_tokens=100,output_tokens=10,cached_input_tokens=None)
        self.assertIsNone(ledger.summary()['cached_input_tokens'])

if __name__=='__main__':unittest.main()
