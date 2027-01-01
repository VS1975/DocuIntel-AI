import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from fastapi import HTTPException
import main

def sample_pdf():
    # Complete minimal valid PDF with real extractable text on page 1.
    stream=b"BT /F1 14 Tf 50 700 Td (Aurora motor warranty is 27 months.) Tj ET"
    objects=[
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream",
    ]
    data=bytearray(b"%PDF-1.4\n")
    offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    xref=len(data)
    data.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for o in offsets[1:]: data.extend(f"{o:010d} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(data)

class DocuIntel(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(main.app,base_url="https://testserver")
        self.headers={"Origin":"https://testserver"}
    def test_extract_pdf_real(self):
        chunks=main.extract("test.pdf",sample_pdf())
        self.assertEqual(chunks[0]["page"],1)
        self.assertIn("27 months",chunks[0]["text"])
    def test_extract_txt_and_chunk(self):
        chunks=main.extract("test.txt",("Aurora motor warranty 27 months. "*50).encode())
        self.assertGreater(len(chunks),1)
        self.assertTrue(all(len(c["text"])<=main.CHUNK for c in chunks))
        self.assertEqual([c["id"] for c in chunks],list(range(1,len(chunks)+1)))
    def test_bad_and_empty_files(self):
        for name,data in [("a.pdf",b"fake"),("a.txt",b"\x00"),("a.txt",b"  ")]:
            with self.subTest(name=name),self.assertRaises(HTTPException):
                main.extract(name,data)
    def test_retrieval(self):
        chunks=[{"id":1,"page":1,"text":"Aurora motor warranty lasts 27 months."},{"id":2,"page":2,"text":"Orchard yields apples and pears."}]
        self.assertEqual([c["id"] for c in main.retrieve("What is the Aurora warranty?",chunks)],[1])
        self.assertEqual(main.retrieve("Quantum gravity?",chunks),[])
    def test_citation_quote_validation(self):
        chunk={"id":1,"page":1,"text":"Aurora motor warranty lasts 27 months."}
        valid={"status":"answer","claims":[{"text":"27 months.","id":1,"quote":"warranty lasts 27 months"}]}
        self.assertEqual(main.validate_answer(valid,[chunk])[0]["id"],1)
        for ident,quote in [(2,"warranty lasts 27 months"),(1,"warranty lasts 99 months")]:
            valid["claims"][0].update(id=ident,quote=quote)
            with self.assertRaises(ValueError): main.validate_answer(valid,[chunk])
    def test_origin_and_size(self):
        r=self.client.post("/api/extract",headers={"X-File-Name":"a.txt"},content=b"hi")
        self.assertEqual(r.status_code,403)
        r=self.client.post("/api/extract",headers={**self.headers,"X-File-Name":"a.txt"},content=b"x"*(main.MAX_FILE+1))
        self.assertEqual(r.status_code,413)
    def test_http_extract_and_grounded_answer(self):
        with patch.object(main,"claim",AsyncMock()) as quota:
            r=self.client.post("/api/extract",headers={**self.headers,"X-File-Name":"demo.pdf"},content=sample_pdf())
            self.assertEqual(r.status_code,200,r.text)
            chunks=r.json()["chunks"]
            claims=[{"text":"27 months.","id":1,"quote":"warranty is 27 months"}]
            with patch.dict(os.environ,{"GEMINI_API_KEY":"test"}),patch.object(main,"ask_gemini",AsyncMock(return_value=claims)) as model:
                r=self.client.post("/api/ask",headers=self.headers,json={"question":"Aurora warranty?","chunks":chunks})
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()["passages"][0]["page"],1)
                model.assert_awaited_once()
            self.assertEqual(quota.await_count,2)
    def test_insufficient_does_not_call_provider(self):
        chunks=main.extract("a.txt",b"Aurora warranties are 27 months.")
        with patch.object(main,"claim",AsyncMock()) as quota,patch.object(main,"ask_gemini",AsyncMock()) as model:
            r=self.client.post("/api/ask",headers=self.headers,json={"question":"Where is Jupiter?","chunks":chunks})
            self.assertEqual(r.json()["status"],"insufficient")
            quota.assert_not_awaited();model.assert_not_awaited()
    def test_forged_or_oversize_passage(self):
        r=self.client.post("/api/ask",headers=self.headers,json={"question":"Aurora warranty?","chunks":[{"id":5,"page":1,"text":"warranty"}]})
        self.assertEqual(r.status_code,422)
    def test_no_remote_document_endpoint(self):
        self.assertEqual(self.client.get("/api/documents/1").status_code,404)
        self.assertIn("Delete document",self.client.get("/").text)

if __name__=="__main__": unittest.main()
