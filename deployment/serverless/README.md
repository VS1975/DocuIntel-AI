# DocuIntel AI — limited serverless portfolio edition

This is a separate FastAPI edition under `deployment/serverless`, not a replacement for the upstream DocsGPT ingestion/agent stack. The original DocsGPT API, Redis/Celery workers, frontend, history, license and vector-store integrations remain untouched. See the root README and upstream documentation for the full local version.

## Architecture

1. One PDF or UTF-8 TXT is uploaded to a bounded same-origin FastAPI endpoint; pypdf extracts real page text. Text is normalized and split into 1,000-character passages with 120-character overlap.
2. File bytes are discarded after processing; indexed passages reside only in JavaScript memory in the current browser tab. Refresh/close/delete discards the index and displayed answer. No remote document IDs, storage, retrieval endpoint, account history or cross-user document library exist. Another tab/user must upload its own file.
3. The question and the bounded index are sent to the server. BM25 lexical scoring selects up to four matching passages; no embeddings or vector search are claimed. A question with no matching terms returns insufficient evidence without calling Gemini.
4. Gemini Flash-Lite receives only the question and selected passages. It is asked for directly supported claims with passage IDs and exact supporting quotations; server validation rejects unrecognized IDs and quotes not literally present in the retrieved text. This validates citation provenance, not factual truth or semantic entailment. Invalid/incomplete model response is reported rather than fabricated.
5. The interface shows file, PDF page or TXT passage, and the actual retrieved text. Deleting clears the local document and answer. Provider retention is outside the app's control.

## Limits and privacy

- 1.5 MB upload, maximum 20 PDF pages, 60,000 extracted text characters and 75 passages; no OCR, password-protected PDFs, persistent cloud document storage, chat history, multi-document queries, upstream multi-agent, or vector retrieval.
- Parser limits reduce decompression/complexity risk; no arbitrary file writes or URLs. Provider request timeout 20 seconds, no retries or paid fallback. Gemini key is server-only.
- Dedicated Supabase Free database holds only a global quota row (no documents or questions). Atomic service-only RPC fails closed: 12 uploads and 8 Gemini requests per UTC day, 15-second cooldown between model requests. An anonymous user cannot read or invoke it; shared demo capacity can be exhausted by others.
- Use synthetic/non-sensitive files only. Free Gemini provider terms may allow use of submitted content for service improvement. No claim of confidential processing, full security audit or guaranteed availability.
- Vercel Hobby, Supabase Free and an unbilled Gemini API project are required. Free-tier quotas may change; Supabase can pause inactive projects. No billing activation or paid infrastructure.

## Deployment

Create a Vercel Hobby FastAPI project with root `deployment/serverless`, 30-second function timeout, production variables `SUPABASE_URL`, `SUPABASE_SECRET_KEY` (new dedicated project secret key, not browser publishable key) and `GEMINI_API_KEY` (free/unbilled). Configure secrets directly in Vercel, never commit them. Apply `quota.sql` once in the dedicated DocuIntel project, not VeriResearch AI's database. Use only a synthetic document for first live validation.
For local tests: `python -m pip install -r deployment/serverless/requirements.txt` and `python -m unittest discover -s deployment/serverless/tests -q`. Mocked provider tests do not establish real deployed Gemini results. Production deployment and live end-to-end acceptance are pending until separately verified.

## Attribution

The MIT-licensed DocsGPT project is credited to Arc53 and contributors; the existing DocuIntel logo is reused verbatim. This isolated serverless adapter is a portfolio contribution, not a claim of original upstream research engine functionality.
