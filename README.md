# MVP RAG Application

A small FastAPI application that indexes local text and PDF documents in Qdrant and answers questions using retrieved context. The RAG flow is kept in `app/rag_pipeline.py` so the loading, chunking, embedding, indexing, retrieval, and generation steps are visible.

## Architecture and data flow

```text
Index: local .txt/.md/.pdf files -> LangChain loaders -> recursive chunks
      -> Ollama nomic-embed-text (768 dimensions) -> Qdrant collection

Ask: question -> Ollama embedding -> Qdrant cosine similarity search
     -> prompt containing retrieved chunks -> OpenAI SDK -> LiteLLM
     -> local Ollama qwen2.5:7b -> answer and retrieved chunks
```

FastAPI serves the API and a small teaching page at `/`. LangChain supplies document loaders, the recursive text splitter, the Ollama embedding integration, and the Qdrant retrieval wrapper. Qdrant persists vectors and payloads; LiteLLM presents an OpenAI-compatible API and routes the configured `qwen-local` model to Ollama's `qwen2.5:7b`.

## Technology stack

- Python 3.11 container; FastAPI and Uvicorn
- LangChain loaders, splitter, `langchain-ollama`, and `langchain-qdrant`
- Ollama `nomic-embed-text` embeddings, with 768-dimensional vectors
- Qdrant with cosine distance
- OpenAI Python SDK calling LiteLLM's OpenAI-compatible endpoint
- LiteLLM routing to Ollama `qwen2.5:7b`
- Docker Compose for local Qdrant; Kubernetes manifests for Qdrant, LiteLLM, and the application

## Project structure

```text
app/                  FastAPI routes, settings, schemas, and RAG pipeline
sample_docs/          Sample Markdown and text documents
templates/index.html  Teaching UI served at /
static/               UI JavaScript and CSS
k8s/                  Kubernetes manifests
Dockerfile            Application image definition
docker-compose.yml    Local Qdrant service
requirements.txt      Python runtime dependencies
requirements-dev.txt  Development quality-check dependency
```

## Indexing workflow

`POST /index` uses `docs_path` from the request when supplied, otherwise `DOCS_PATH` (default: the repository's `sample_docs/`). It examines files directly inside that folder, in name order, and supports `.txt`, `.md`, and `.pdf`. Text files are read as UTF-8; PDFs are loaded page by page. Unsupported extensions and nested folders are skipped.

`RecursiveCharacterTextSplitter` uses `CHUNK_SIZE` (500 by default) and `CHUNK_OVERLAP` (100). Each chunk is embedded directly through Ollama's `nomic-embed-text` by default. The collection is created with the embedding output dimension (768 for the configured model) and cosine distance. Qdrant points contain the vector and payload fields `text`, `metadata.source`, `metadata.chunk_index`, and optional one-based PDF `metadata.page`.

**Every successful indexing run recreates the configured Qdrant collection and replaces its contents.** Index only the intended complete document set; this endpoint does not incrementally add or update files. Empty/unsupported input fails before collection recreation.

## Query workflow

`POST /ask` checks that the collection exists, embeds the question through Ollama, then asks Qdrant for the `top_k` nearest chunks (default 3). The app builds a prompt instructing the model to answer only from retrieved context. If there are no results or the highest returned score is below `SIMILARITY_THRESHOLD` (default 0.35), generation is skipped and a conservative message is returned. Otherwise the prompt is sent with the OpenAI SDK to LiteLLM, using router model `qwen-local`; the Kubernetes LiteLLM config maps this to `ollama/qwen2.5:7b`.

## API

FastAPI's interactive schema is available at `/docs` when the service is running.

### `GET /health`

Returns `{"status":"ok"}`. This is a process health response and does not check downstream services.

### `POST /index`

Request fields are optional; an empty object indexes the configured default folder.

```json
{"docs_path":"sample_docs"}
```

Response includes `collection_name`, `documents_loaded`, `chunks_indexed`, `embedding_model`, `chunk_size`, `chunk_overlap`, and `indexed_chunks` (each with `id`, `source`, `chunk_index`, optional `page`, and `text_preview`). Errors for missing folders or no supported documents return HTTP 400; other errors return HTTP 500.

### `POST /ask`

`question` is required and non-empty. `top_k` is an optional positive integer override.

```json
{"question":"How many remote days per week are allowed?","top_k":3}
```

Response shape:

```json
{
  "answer":"The answer based on retrieved context.",
  "prompt_used":"Answer the question using only the context below...",
  "retrieved_chunks":[
    {"score":0.8,"text":"Retrieved document text","metadata":{"source":"company_handbook.md","chunk_index":0,"page":null}}
  ]
}
```

An absent Qdrant collection or invalid question flow returns HTTP 400; other failures return HTTP 500.

## Configuration

Settings are read from environment variables (Pydantic settings also reads `.env` in the current working directory). Defaults are defined in `app/config.py`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant HTTP endpoint |
| `QDRANT_COLLECTION_NAME` | `sample_docs` | Collection to recreate, write, and search |
| `DOCS_PATH` | repository `sample_docs/` | Default source folder |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint used for embeddings |
| `CHUNK_SIZE` | `500` | Chunk size passed to the splitter |
| `CHUNK_OVERLAP` | `100` | Split overlap |
| `TOP_K` | `3` | Default retrieval count |
| `SIMILARITY_THRESHOLD` | `0.35` | Lowest accepted best retrieval score for generation |
| `LITELLM_API_BASE` | `http://litellm.platform.svc.cluster.local:4000` | LiteLLM endpoint (the code appends `/v1`) |
| `LITELLM_API_KEY` | empty string | API key passed to the OpenAI SDK |
| `ROUTER_MODEL` | `qwen-local` | Model alias sent to LiteLLM |

The checked-in `.env.example` is stale: it still specifies SentenceTransformers and `ANSWER_MODEL`, which the current code does not use, and omits the Ollama and LiteLLM settings. Copying it as-is overrides the current embedding default with an obsolete model name. Set the current variables above in `.env` instead; update of `.env.example` is outside this README-only change.

## Local development

Prerequisites: Python 3.11, Docker Compose, and an Ollama service reachable from the application with `nomic-embed-text` available. LiteLLM must also be reachable and configured with the `qwen-local` model alias for answers. Ollama embedding calls and LiteLLM generation are separate integrations.

1. Start Qdrant:

   ```sh
   docker compose up -d qdrant
   ```

2. Create and activate a virtual environment, then install runtime requirements:

   ```sh
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

3. Configure the relevant settings in `.env`. For a local Ollama and LiteLLM setup, set `OLLAMA_BASE_URL`, `LITELLM_API_BASE`, `LITELLM_API_KEY`, and `ROUTER_MODEL` to values reachable from the host. The default LiteLLM URL is the Kubernetes service address and generally will not work from a local process.

4. Start the API:

   ```sh
   uvicorn app.main:app --reload
   ```

   The UI and API are served at `http://localhost:8000`; API documentation is at `/docs`.

Index and ask using curl:

```sh
curl -X POST http://localhost:8000/index -H "Content-Type: application/json" -d '{}'
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question":"How many remote days per week are allowed?"}'
```

## Docker

Build and run the API image from the repository root:

```sh
docker build -t rag-app:local .
docker run --rm -p 8000:8000 \
  -e QDRANT_URL=http://host.docker.internal:6333 \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e LITELLM_API_BASE=http://host.docker.internal:4000 \
  -e LITELLM_API_KEY=your-key \
  rag-app:local
```

Start Qdrant separately with `docker compose up -d qdrant`. Ensure Ollama and LiteLLM are running and their endpoints and model alias are configured. The Dockerfile copies `app/`, `static/`, and `templates/`, but not `sample_docs/`; therefore mount a document directory at `/app/sample_docs` or pass a `docs_path` that exists inside the container before indexing. The Compose file defines Qdrant only; it does not define the API, Ollama, or LiteLLM services.

## Kubernetes

The manifests place `rag-app` and its ClusterIP service in namespace `team-a`; Qdrant and LiteLLM are in `platform`. The app image referenced by the manifest is `reg.entekhabgroup.com/mlops-project/rag-app:v0.2.1` (Harbor repository `reg.entekhabgroup.com/mlops-project/rag-app`). Qdrant uses a PVC; LiteLLM's config maps alias `qwen-local` to `ollama/qwen2.5:7b`. The app uses the cluster DNS endpoints for Qdrant and LiteLLM and mounts a ConfigMap as `/app/sample_docs`.

The repository does not include namespace creation, the `rag-sample-docs` ConfigMap, or the referenced secrets (`litellm-app-secret`, `litellm-secret`, and `litellm-db-secret`). Create these prerequisites with environment-specific values before applying dependent manifests. The manifests also assume the `platform` namespace and reachable Ollama at `host.docker.internal:11434`; that address must resolve from the cluster for embeddings and LiteLLM generation.

Apply the checked-in resources after prerequisites exist:

```sh
kubectl apply -f k8s/qdrant.yaml
kubectl apply -f k8s/litellm-config.yaml
kubectl apply -f k8s/litellm.yaml
kubectl apply -f k8s/rag-app.yaml
```

`k8s/quota.yaml` can be applied for the `team-a` resource quota. PostgreSQL manifests are also present under `k8s/postgres/`; they are not referenced by the application code, while the LiteLLM deployment expects its database URL through a secret. The repository does not provide a complete cluster bootstrap or a public ingress/LoadBalancer; the app service is ClusterIP. No image build or push pipeline is defined in these Kubernetes manifests.

## Testing and quality checks

There is no test suite in the repository and no test command is configured. The GitHub Actions workflow and Jenkinsfile run Ruff linting; install the development dependency and run:

```sh
pip install -r requirements-dev.txt
ruff check .
```

Manual smoke checks can call `GET /health`, then index documents and ask a question as shown above. These exercise dependencies such as Ollama, Qdrant, and LiteLLM and are not automated tests.

## Current limitations and possible improvements

- `/index` destroys and recreates the collection each time; there is no incremental indexing or rollback.
- Only top-level `.txt`, `.md`, and `.pdf` files are loaded; there is no upload route.
- Retrieval returns nearest chunks and uses a score threshold, with no reranking, metadata filtering, or citations embedded in the generated answer.
- `/health` reports application status without checking Qdrant, Ollama, or LiteLLM availability.
- There is no authentication or authorization, and error responses expose exception text.
- The Docker Compose setup starts only Qdrant, and the Docker image does not include sample documents.
- The Kubernetes manifests rely on external namespaces, secrets, sample-document ConfigMap, and an Ollama endpoint not provisioned here.
- Tests, incremental indexing, service readiness checks, and a documented end-to-end deployment setup would be useful next steps.
