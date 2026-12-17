"""Exercise the real upload route without database or OCR side effects."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'finance-rag'))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from v1.api.routes.documents import router, get_document_service


class TestImageUploadFormats(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router, prefix='/documents')
        self.service = Mock()
        app.dependency_overrides[get_document_service] = lambda: self.service
        self.client = TestClient(app)

    def test_images_and_existing_documents_reach_ingestion(self):
        for filename in ('report.pdf', 'report.docx', 'slides.pptx', 'scan.jpg',
                         'scan.jpeg', 'scan.png', 'scan.webp', 'SCAN.PNG', 'SLIDES.PPTX'):
            with self.subTest(filename=filename):
                self.service.process_upload.reset_mock()
                self.service.process_upload.return_value = {
                    'document_id': 'doc_test', 'workspace_id': 'ws', 'company_id': 'co',
                    'status': 'COMPLETED', 'filename': filename,
                    'evidence_count': 1, 'chunks_count': 1,
                }
                response = self.client.post('/documents/upload',
                    data={'workspace_id': 'ws', 'company_id': 'co'},
                    files={'file': (filename, b'fixture', 'application/octet-stream')})
                self.assertEqual(response.status_code, 200, response.text)
                uploaded_file, workspace, company = self.service.process_upload.call_args.args
                self.assertEqual(uploaded_file.filename, filename)
                self.assertEqual((workspace, company), ('ws', 'co'))

    def test_unsupported_extension_does_not_reach_ingestion(self):
        response = self.client.post('/documents/upload',
            data={'workspace_id': 'ws', 'company_id': 'co'},
            files={'file': ('scan.png.exe', b'fixture', 'image/png')})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['detail']['error']['code'], 'UNSUPPORTED_FILE')
        self.assertIn('.png', response.json()['detail']['error']['message'])
        self.service.process_upload.assert_not_called()


if __name__ == '__main__':
    unittest.main()
