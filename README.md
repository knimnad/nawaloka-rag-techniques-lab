# Context Engineering RAG System for the Nawaloka Hospital Web Corpus

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![LangChain](https://img.shields.io/badge/LangChain-LCEL-green.svg)](https://python.langchain.com/)
[![ChromaDB](https://img.shields.io/badge/vector_store-ChromaDB-orange.svg)](https://www.trychroma.com/)
[![RAG](https://img.shields.io/badge/pipeline-RAG-red.svg)](#)
[![CAG](https://img.shields.io/badge/cache-CAG-yellow.svg)](#)
[![CRAG](https://img.shields.io/badge/retrieval-CRAG-purple.svg)](#)
[![License: MIT](https://img.shields.io/badge/license-MIT-black.svg)](./LICENSE)

A production-style Retrieval-Augmented Generation system built on top of a crawled healthcare website corpus. The project covers the full pipeline from web ingestion to chunking, embedding, vector indexing, grounded answer generation, semantic caching, and corrective retrieval.

This repository is structured as an installable Python package under `src/` and executed primarily through a staged notebook workflow. It demonstrates practical implementation of modern context engineering techniques rather than only describing them at a high level.

## Executive Summary

This project implements an end-to-end question answering system over public web content from the Nawaloka Hospital website. The system:

- crawls and normalizes website content into a local corpus,
- transforms documents into retrieval-ready chunks using multiple chunking strategies,
- embeds and indexes those chunks in a persistent Chroma vector store,
- answers user questions with citation-grounded RAG,
- accelerates repeated queries with semantic cache-based CAG,
- improves low-confidence retrieval with CRAG-style corrective retrieval,
- organizes the codebase using a layered architecture with domain, application, and infrastructure boundaries.

The codebase also includes a project scaffold generator in `template.py`, showing how the same architecture can be generalized into a reusable project template.

## What This Repository Demonstrates

This repository was built to show practical skill across the full LLM application lifecycle:

- data acquisition from the web,
- content extraction and markdown normalization,
- corpus preparation and chunk design,
- embedding and vector database construction,
- retrieval chain orchestration with LangChain LCEL,
- prompt design for grounded generation,
- semantic caching for latency and cost reduction,
- retrieval correction with confidence heuristics,
- centralized configuration and provider abstraction,
- packaging and repository organization suitable for extension into a larger application.

## End-to-End System Overview

```text
Seed URLs
  -> Web crawler
  -> Markdown corpus + JSONL documents
  -> Chunking strategies
  -> Embeddings
  -> Chroma vector index
  -> Retriever
  -> RAG / CAG / CRAG services
  -> Grounded answers with source citations
```

## Core Capabilities

### 1. Web Ingestion

Two crawler implementations are included:

- `SimpleWebCrawler`
  - requests-based synchronous crawler
  - stable for Windows + Jupyter workflows
  - used in the current notebook execution path
- `NawalokaWebCrawler`
  - Playwright-based asynchronous crawler
  - supports JavaScript-rendered pages
  - included for more advanced crawling scenarios

The crawler stage extracts:

- page title,
- headings,
- normalized markdown content,
- discovered internal links,
- crawl depth metadata.

### 2. Chunking

The codebase implements five chunking strategies:

| Strategy | Purpose | Implemented in code | Used in current notebook pipeline |
| --- | --- | --- | --- |
| Semantic / heading-aware | Preserve topical boundaries using markdown headers | Yes | Yes |
| Fixed-window | Uniform chunk sizes for predictable embedding behavior | Yes | Yes |
| Sliding-window | Higher recall through overlapping spans | Yes | Yes |
| Parent-child | Retrieve small units while generating from larger parent context | Yes | Not wired into the current notebook pipeline |
| Late chunking | Index larger passages and split near query matches at retrieval time | Yes | Not wired into the current notebook pipeline |

This matters because chunking is not a preprocessing detail in a RAG system. It directly affects:

- retrieval precision,
- context completeness,
- vector index size,
- answer grounding quality,
- cost and latency.

### 3. Persistent Vector Search

The current indexing workflow uses:

- ChromaDB as the vector store,
- OpenAI-compatible embeddings through the infrastructure abstraction,
- persistent storage under `data/vectorstore`.

All indexed chunks retain metadata such as:

- source URL,
- title,
- chunking strategy,
- chunk index,
- optional structural information.

### 4. RAG

The repository includes a standard Retrieval-Augmented Generation implementation using LangChain Expression Language.

Pipeline shape:

```text
query
  -> retriever
  -> context formatting
  -> RAG prompt
  -> chat model
  -> string output
```

The RAG service is implemented in:

- `src/context_engineering/application/chat_service/rag_service.py`

### 5. CAG

The project implements Cache-Augmented Generation through a semantic cache:

- static FAQ-style cache entries,
- dynamic query history with TTL,
- cosine similarity matching between query embeddings and cached embeddings,
- fast short-circuiting of repeated or paraphrased questions.

This improves:

- latency,
- cost efficiency,
- user experience on repetitive question sets.

The cache implementation is separated cleanly into:

- `CAGCache` for storage and semantic matching,
- `CAGService` for orchestration on top of `RAGService`.

### 6. CRAG

The project also implements a corrective retrieval path:

- perform initial retrieval,
- compute confidence using a retrieval heuristic,
- if confidence is below threshold, expand retrieval,
- generate the answer from the corrected evidence set.

This is implemented in:

- `src/context_engineering/application/chat_service/crag_service.py`

In the current codebase, confidence is heuristic-based rather than model-graded. That makes the implementation lightweight and easy to inspect while still demonstrating corrective retrieval design.

## Repository Structure

```text
.
├── config/
│   ├── config.yaml
│   ├── faqs.yaml
│   └── models.yaml
├── data/
│   ├── cag_cache/
│   ├── nawaloka_markdown/
│   ├── vectorstore/
│   ├── chunks_fixed.jsonl
│   ├── chunks_semantic.jsonl
│   ├── chunks_sliding.jsonl
│   └── nawaloka_docs.jsonl
├── notebooks/
│   ├── 01_crawl_nawaloka.ipynb
│   ├── 02_chunk_and_embed.ipynb
│   └── 03_chat_with_web_demo.ipynb
├── src/
│   └── context_engineering/
│       ├── application/
│       │   ├── chat_service/
│       │   ├── evaluation_service/
│       │   └── ingest_documents_service/
│       ├── domain/
│       │   ├── prompts/
│       │   └── tools/
│       ├── infrastructure/
│       │   ├── api/
│       │   ├── db/
│       │   ├── llm_providers/
│       │   └── monitoring/
│       ├── __init__.py
│       └── config.py
├── .env.example
├── pyproject.toml
├── requirements.txt
├── template.py
└── uv.lock
```

## Architectural Design

The repository follows a layered package design:

### Domain Layer

Location:

- `src/context_engineering/domain/`

Responsibilities:

- core dataclasses such as `Document`, `Chunk`, `Evidence`, `RAGQuery`, `RAGResponse`,
- prompt templates,
- pure utility logic such as formatting retrieved documents and computing confidence.

### Application Layer

Location:

- `src/context_engineering/application/`

Responsibilities:

- document ingestion workflows,
- chunk orchestration,
- web crawling services,
- RAG, CAG, and CRAG orchestration.

This is where the use cases live.

### Infrastructure Layer

Location:

- `src/context_engineering/infrastructure/`

Responsibilities:

- chat model factory creation,
- embedding model factory creation,
- external integration boundaries.

### Configuration Layer

Location:

- `src/context_engineering/config.py`
- `config/config.yaml`
- `config/models.yaml`
- `config/faqs.yaml`

Responsibilities:

- environment-independent settings,
- model selection,
- chunking parameters,
- cache thresholds,
- retrieval settings,
- FAQ bootstrap content.

## Technical Implementation Details

### Chat Model Abstraction

Chat model creation is centralized in:

- `src/context_engineering/infrastructure/llm_providers/llm_services.py`

The code supports provider-driven model selection through config, with model names defined in `config/models.yaml`. The abstraction is intended to support OpenRouter and direct provider access patterns while keeping model selection outside the application layer.

### Embedding Abstraction

Embedding model creation is centralized in:

- `src/context_engineering/infrastructure/llm_providers/embeddings.py`

This keeps embedding selection consistent across indexing, cache matching, and any future retrieval extensions.

### Prompting

Prompt templates live in:

- `src/context_engineering/domain/prompts/rag_templates.py`

The RAG prompt is structured to:

- restrict the model to provided context,
- encourage inline source citation behavior,
- avoid unsupported medical recommendations,
- produce concise grounded responses.

### Retrieval Confidence

The current confidence heuristic combines:

- keyword overlap,
- average content richness,
- chunk strategy diversity.

This is implemented in:

- `src/context_engineering/domain/utils.py`

### Semantic Cache Design

The cache layer stores:

- embedded FAQ queries,
- embedded dynamic history queries,
- cached answers,
- evidence URL references,
- timestamps for TTL-based pruning.

This makes the cache semantically aware rather than exact-string based.

## Current Data Artifacts in This Repository

The repository already contains generated artifacts from a completed run:

| Artifact | Current state |
| --- | --- |
| Crawled document corpus | `data/nawaloka_docs.jsonl` with 41 records |
| Semantic chunks | `data/chunks_semantic.jsonl` with 1015 chunks |
| Fixed chunks | `data/chunks_fixed.jsonl` with 968 chunks |
| Sliding chunks | `data/chunks_sliding.jsonl` with 1654 chunks |
| Vector index | persisted under `data/vectorstore/` |
| Semantic cache | persisted under `data/cag_cache/` |
| Markdown snapshots | stored under `data/nawaloka_markdown/` |

These artifacts are useful for both demonstration and debugging because they make the full pipeline inspectable after execution.

## Notebook Workflow

The practical end-to-end execution flow of this project is notebook-driven.

### Notebook 01: Crawl

File:

- `notebooks/01_crawl_nawaloka.ipynb`

Purpose:

- crawl the target website,
- extract and save markdown snapshots,
- build a consolidated JSONL corpus.

Important note:

- the notebook currently uses `SimpleWebCrawler` for a reliable Windows + Jupyter workflow.

### Notebook 02: Chunk and Embed

File:

- `notebooks/02_chunk_and_embed.ipynb`

Purpose:

- load the crawled corpus,
- apply chunking strategies,
- save chunk files,
- build and persist the Chroma vector store.

Current notebook scope:

- semantic chunking,
- fixed chunking,
- sliding chunking.

### Notebook 03: Chat with Web

File:

- `notebooks/03_chat_with_web_demo.ipynb`

Purpose:

- load the persisted vector store,
- initialize the retriever,
- compare RAG, CAG, and CRAG,
- inspect latency, retrieval behavior, and answer quality.

## Setup

### Prerequisites

- Python 3.10+
- Conda or `venv`
- Jupyter Notebook or JupyterLab
- API key for OpenRouter or a supported provider

### Environment Setup

Using Conda:

```powershell
conda create -n aee python=3.11 -y
conda activate aee
pip install -r requirements.txt
python -m playwright install
```

Using `venv`:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install
```

Create the environment file:

```powershell
Copy-Item .env.example .env
```

Then populate `.env` with the credentials you actually intend to use.

### Validate Configuration

```powershell
python -c "from context_engineering.config import validate, dump; validate(); dump()"
```

## Running the Project

Start Jupyter:

```powershell
jupyter notebook
```

Run the notebooks in this order:

1. `notebooks/01_crawl_nawaloka.ipynb`
2. `notebooks/02_chunk_and_embed.ipynb`
3. `notebooks/03_chat_with_web_demo.ipynb`

## Programmatic Usage

### Standard RAG

```python
from langchain_community.vectorstores import Chroma

from context_engineering.config import VECTOR_DIR, TOP_K_RESULTS
from context_engineering.infrastructure.llm_providers import get_chat_llm, get_default_embeddings
from context_engineering.application.chat_service import RAGService

embeddings = get_default_embeddings()
llm = get_chat_llm()

vectorstore = Chroma(
    persist_directory=str(VECTOR_DIR),
    embedding_function=embeddings,
)

retriever = vectorstore.as_retriever(search_kwargs={"k": TOP_K_RESULTS})
rag_service = RAGService(retriever=retriever, llm=llm, k=TOP_K_RESULTS)

result = rag_service.generate("What cardiology services are available?")
print(result["answer"])
print(result["evidence_urls"])
```

### CAG

```python
from context_engineering.config import CACHE_DIR, KNOWN_FAQS
from context_engineering.application.chat_service import CAGCache, CAGService

cache = CAGCache(cache_dir=CACHE_DIR, embedder=embeddings, similarity_threshold=0.90)
cag_service = CAGService(rag_service=rag_service, cache=cache)

cag_service.load_faqs(KNOWN_FAQS)
result = cag_service.generate("How do I book an appointment at Nawaloka?")
print(result["cache_hit"], result["cache_source"])
print(result["answer"])
```

### CRAG

```python
from context_engineering.application.chat_service import CRAGService
from context_engineering.config import CRAG_EXPANDED_K

crag_service = CRAGService(
    retriever=retriever,
    llm=llm,
    initial_k=TOP_K_RESULTS,
    expanded_k=CRAG_EXPANDED_K,
)

result = crag_service.generate("What emergency and critical care services are available?")
print(result["confidence_initial"], result["confidence_final"])
print(result["correction_applied"])
print(result["answer"])
```

## Configuration Surface

Main runtime configuration is split into three files:

- `config/config.yaml`
  - provider defaults,
  - chunk sizes and overlaps,
  - retrieval parameters,
  - cache thresholds,
  - crawl settings,
  - data paths
- `config/models.yaml`
  - chat model registry by provider and capability tier
- `config/faqs.yaml`
  - seed FAQ questions for semantic cache warming

Secrets are intentionally kept out of these files and are expected in `.env`.

## Engineering Notes

The most important implementation notes for reviewers are:

- The service layer implements five chunking strategies, but the current end-to-end notebook pipeline indexes three of them.
- The repository includes both a requests-based crawler and a Playwright-based crawler. The notebook path uses the requests-based crawler for execution stability.
- The vector index and chunk outputs are persisted locally, so runs are inspectable and reproducible at the data artifact level.
- The project is package-structured rather than notebook-only. The notebooks consume code from `src/context_engineering/` instead of duplicating logic inline.
- `template.py` is not part of the RAG runtime. It is a separate scaffold generator that can create similarly structured projects.

## Technical Competencies Demonstrated

This repository demonstrates practical experience with:

- web crawling and HTML-to-markdown conversion,
- corpus construction and structured metadata preservation,
- chunking strategy design and tradeoff analysis,
- embedding pipelines and vector indexing,
- retriever construction and LCEL-based RAG orchestration,
- semantic caching and similarity search,
- retrieval confidence heuristics and corrective retrieval,
- provider abstraction and centralized configuration,
- persistent local artifact management for reproducibility,
- layered Python package design for AI applications.

## Known Gaps and Future Extensions

The current implementation is strong as an inspectable end-to-end prototype, with clear extension points:

- wire parent-child and late-chunk retrieval into the notebook pipeline,
- add automated tests around chunkers and cache behavior,
- add stricter crawler cleanup to remove noisy base64-heavy content from the corpus,
- move from notebook-only execution into a CLI or API surface,
- replace deprecated vector store imports where applicable,
- add evaluation metrics for retrieval quality and answer grounding.

## License

MIT License.

