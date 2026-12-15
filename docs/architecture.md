# How one question reaches a source

```mermaid
flowchart TD
  Q["Question and hiking area"] --> G{"Needs a live update?"}
  G -->|Yes| R["Official park notices"]
  G -->|No| P{"General visitor question?"}
  P -->|Yes| H["Cited park guide sections"]
  P -->|No| B["BM25 term search"]
  P -->|No| V["BGE vectors in Qdrant"]
  B --> F["Reciprocal rank fusion"]
  V --> F
  F --> E{"Relevant evidence?"}
  E -->|No| A["Abstain"]
  E -->|Yes| N["Retrieved field note"]
  N --> D["Cited evidence answer"]
  N --> L["Optional local Qwen draft"]
  L --> C{"Entailment and number checks"}
  C -->|Pass| S["Cited model answer"]
  C -->|Fail| D
```

The Plan your visit tab and general visitor questions use the same park-specific passage IDs for fees, parking and hikes. Specific questions about a named trail or permit go through retrieval.

The shipped corpus consists of reviewed notes with traceable publisher excerpts. Each note has a stable passage ID and a parent source. The index uses these same LlamaIndex nodes for sparse and dense retrieval. Park filtering applies on both retrieval paths before ranking. The dense path embeds the question using BGE-small-en-v1.5 and queries a local Qdrant collection by cosine similarity. BM25 uses k1 = 1.2 and b = 0.75. Equal-weight reciprocal rank fusion combines the two top-12 lists with k = 60.

At this size, an ephemeral Qdrant collection built from a content-hashed local embedding cache (`models/embeddings.npz`) keeps startup and warm refreshes fast without running a separate database server. Unchanged passages reuse their cached BGE vectors and only new or edited notes are embedded. Sparse BM25 postings are precomputed per park at index load, and Streamlit caches both the ONNX encoder and the active index across reruns. Run the evaluation before expanding coverage or changing the embedding model.

Passages are short enough to keep a rule and its exceptions together. The ingestion helper prepares longer web sections and PDF pages using a 384-word limit with 48 words of overlap. Short reviewed notes are indexed whole. A copied publisher excerpt is displayed separately from the editorial field note.

The optional Qwen2.5-0.5B-Instruct model selects evidence and drafts an answer on device. A separate DeBERTa natural language inference model checks the draft in both directions. Added numbers cause a fallback. These checks are automated proxies for faithfulness. A related or correctly cited passage can still fail to answer the visitor’s question.

Each chat turn is evaluated independently within the selected area. An explicit supported area in the question changes the scope for that turn. The app keeps a conversation history per selected area. Ask follow-ups with enough detail to identify the topic.
