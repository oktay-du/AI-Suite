#!/usr/bin/env python3
"""Semantic archive search (RAG top-k) over the Obsidian vault. Complements grep:
grep finds exact words, this finds matching meaning in other words/languages.

Usage:
  py archive-search.py --build              # (re)build index, incremental by file hash
  py archive-search.py "question" [--top 3]    # print top-k chunks with source paths

Embeddings: fastembed ONNX, multilingual-e5-large (DE/EN/TR cross-lingual, CPU).
Install once: py -m pip install fastembed
Index: C:\\AI\\archiv\\index\\ (chunks.jsonl + vectors.npy + files.json)
Indexed: Knowledge/01-packs, 08-library and Memory/ managed notes (.md).
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

VAULT = Path(
    os.environ.get("OBSIDIAN_VAULT", (str(Path.home()) + "\\Obsidian\\QwenArchiv"))
)
INDEX = Path(
    os.environ.get(
        "SUITE_ARCHIVE_INDEX", str(Path(__file__).resolve().parents[1] / "archiv/index")
    )
)
ROOTS = [
    VAULT / "Knowledge" / d
    for d in (
        "01-packs",
        "05-summaries",
        "07-project-memory",
        "08-library",
        "09-audio",
        "10-images",
        "11-videos",
        "12-websites",
        "13-configs",
        "15-documents",
        "16-code",
        "Apps",
    )
] + [VAULT / "Memory"]
# 14-credentials deliberately not indexed
MODEL = "qwen3-embedding"  # via llama router iGPU, 1024 dim, 32k ctx
CHUNK, OVERLAP = 1200, 200


def gateway_opener():
    import urllib.request

    class LocalOnly(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    return urllib.request.build_opener(urllib.request.ProxyHandler({}), LocalOnly())


def embedder():
    return None if os.environ.get("ARCHIVE_SEARCH_MOCK") else "router"


def embed(model, texts, kind="passage"):
    import numpy as np

    if model is None:  # mock: hashed bag of words, only for tests
        vecs = []
        for t in texts:
            v = np.zeros(256, dtype="float32")
            for w in re.findall(r"\w+", t.lower()):
                v[int(hashlib.sha256(w.encode()).hexdigest(), 16) % 256] += 1
            vecs.append(v)
        arr = np.array(vecs)
    else:
        import urllib.request

        vecs = []
        import http.client
        import time
        import urllib.error

        local = gateway_opener()
        for i in range(0, len(texts), 3):
            batch = texts[i : i + 3]
            body = json.dumps({"model": MODEL, "input": batch}).encode()
            req = urllib.request.Request(
                "http://127.0.0.1:8091/v1/embeddings",
                data=body,
                headers={"Content-Type": "application/json"},
            )
            for attempt in range(3):
                try:
                    with local.open(req, timeout=600) as r:
                        rows = sorted(json.load(r)["data"], key=lambda d: d["index"])
                    if [d["index"] for d in rows] != list(range(len(batch))):
                        raise ValueError("Incomplete embedding response")
                    vecs.extend(d["embedding"] for d in rows)
                    break
                except (ConnectionError, http.client.IncompleteRead):
                    if attempt == 2:
                        raise
                    time.sleep(attempt + 1)
                except urllib.error.HTTPError as exc:
                    # The local gateway labels a truncated upstream JSON reply.
                    # Never retry malformed inputs or resource-manager denials.
                    if (
                        exc.code != 400
                        or b"JSONDecodeError" not in exc.read(2048)
                        or attempt == 2
                    ):
                        raise
                    time.sleep(attempt + 1)
        arr = np.array(vecs, dtype="float32")
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    return arr / np.maximum(norms, 1e-9)


def chunks_of(text):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    out, start = [], 0
    while start < len(text):
        end = min(start + CHUNK, len(text))
        if end < len(text):
            cut = text.rfind("\n\n", start + CHUNK // 2, end)
            if cut > start:
                end = cut
        piece = text[start:end].strip()
        if len(piece) > 80:
            out.append(piece)
        start = max(end - OVERLAP, start + 1) if end < len(text) else end
    return out


def allowed_note(path: Path) -> bool:
    """Reject pending proposals and every link along the original vault path."""
    try:
        root = VAULT.absolute()
        path = path.absolute()
        relative = path.relative_to(root)
        if ".." in relative.parts or path.suffix.lower() != ".md":
            return False
        if not any(path.is_relative_to(r.absolute()) for r in ROOTS):
            return False
        current = root
        for part in ("", *relative.parts):
            current /= part
            if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
                return False
        return (
            path.resolve(strict=True).is_relative_to(root.resolve(strict=True))
            and path.is_file()
            and path.stat().st_nlink == 1
            and path.stat().st_size <= 4 * 1024**2
        )
    except (ValueError, RuntimeError, OSError):
        return False


_directory_cache = {}


def scan_files():
    """Poll directory identities. Never cache permission decisions or note contents."""
    pending = list(ROOTS)
    rows = []
    live = {}
    while pending:
        folder = pending.pop()
        if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
            continue
        if folder.resolve() != folder.absolute():
            continue
        stat = folder.stat()
        identity = (stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns)
        cached = _directory_cache.get(folder)
        if cached and cached[0] == identity:
            entries = cached[1]
        else:
            entries = tuple(folder.iterdir())
        if len(live) < 4096:
            live[folder] = (identity, entries)
        for item in entries:
            if item.is_symlink() or item.is_junction():
                continue
            if item.is_dir():
                pending.append(item)
            elif item.suffix.lower() == ".md" and allowed_note(item):
                rows.append(item)
    _directory_cache.clear()
    _directory_cache.update(live)
    return sorted(rows)


def read_source(path):
    if not allowed_note(path):
        raise ValueError("Source access changed")
    data = path.read_bytes()
    return (
        path,
        hashlib.sha256(data).hexdigest(),
        chunks_of(data.decode("utf-8", "ignore")),
    )


def source_batches():
    # File I/O and hashlib release the GIL. Avoid shipping note data to another process.
    from concurrent.futures import ThreadPoolExecutor
    from itertools import batched

    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="suite-index") as pool:
        for paths in batched(scan_files(), 12):
            yield from pool.map(read_source, paths)


def space():
    return (
        f"{MODEL}|{CHUNK}|{OVERLAP}|"
        + hashlib.sha256(
            json.dumps(
                [
                    str(VAULT.resolve()),
                    [str(root.resolve()) for root in ROOTS],
                    os.getenv("SUITE_ARCHIVE_REVISION", ""),
                    os.getenv("SUITE_PROFILE", ""),
                    os.getenv("ARCHIVE_SEARCH_MOCK", ""),
                ]
            ).encode()
        ).hexdigest()
    )


def validate_chunks(chunks, files):
    """Reject the whole generation before providing any text to a ranker."""
    checked = {}
    for row in chunks:
        path = Path(row["path"])
        if path not in checked:
            if not allowed_note(path):
                raise ValueError("Archive path unavailable. Rebuild the index.")
            data = path.read_bytes()
            if files.get(str(path)) != hashlib.sha256(data).hexdigest():
                raise ValueError("Archive changed. Rebuild the index.")
            checked[path] = set(chunks_of(data.decode("utf8", "ignore")))
        if row["text"] not in checked[path]:
            raise ValueError("Invalid cached excerpt. Rebuild the index.")


def build(embedding=None):
    import numpy as np

    INDEX.mkdir(parents=True, exist_ok=True)
    state_path = INDEX / "files.json"
    old_state = (
        json.loads(state_path.read_text(encoding="utf-8"))
        if state_path.exists()
        else {}
    )
    model_path = INDEX / "model.txt"
    if (
        not model_path.exists()
        or model_path.read_text(encoding="utf-8").strip() != space()
    ):
        old_state = {}  # embedding model changed: never mix vector spaces
    old_chunks = []
    chunks_path = INDEX / "chunks.jsonl"
    if old_state and chunks_path.exists():
        old_chunks = [
            json.loads(l)
            for l in chunks_path.read_text(encoding="utf-8").splitlines()
            if l
        ]
    old_vecs = (
        np.load(INDEX / "vectors.npy", allow_pickle=False)
        if (INDEX / "vectors.npy").exists() and old_chunks
        else None
    )
    by_file = {}
    if old_vecs is not None and len(old_vecs) == len(old_chunks):
        for i, c in enumerate(old_chunks):
            by_file.setdefault(c["path"], []).append((c, old_vecs[i]))

    new_chunks, new_vecs, state = [], [], {}
    reused = embedded = 0
    pending = {}

    def flush():
        if not pending:
            return
        pieces = list(pending)
        vectors = embed(embedder(), pieces) if embedding is None else embedding(pieces)
        for piece, vector in zip(pieces, vectors, strict=True):
            for idx in pending[piece]:
                new_vecs[idx] = vector
        pending.clear()

    for p, digest, pieces in source_batches():
        key = str(p)
        state[key] = digest
        old = by_file.get(key, [])
        if old_state.get(key) == digest and [row["text"] for row, _ in old] == pieces:
            for c, v in old:
                new_chunks.append(c)
                new_vecs.append(v)
            reused += 1
            continue
        previous = {c["text"]: v for c, v in old}
        for piece in pieces:
            new_chunks.append({"path": key, "text": piece})
            new_vecs.append(previous.get(piece))
            if new_vecs[-1] is None:
                pending.setdefault(piece, []).append(len(new_vecs) - 1)
                if len(pending) >= 12:
                    flush()
        embedded += 1
    flush()
    if not new_chunks:
        # Clear only managed cache entries. No source notes are modified.
        state_path.write_text("{}", encoding="utf8")
        chunks_path.write_text("", encoding="utf8")
        (INDEX / "vectors.npy").unlink(missing_ok=True)
        raise SystemExit("No files to index.")
    if (
        reused == len(state)
        and state == old_state
        and len(old_chunks) == len(new_chunks)
    ):
        return
    chunks_path.write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in new_chunks),
        encoding="utf-8",
    )
    np.save(INDEX / "vectors.npy", np.array(new_vecs, dtype="float32"))
    state_path.write_text(json.dumps(state), encoding="utf-8")
    model_path.write_text(space(), encoding="utf-8")
    print(
        f"Index built: {len(new_chunks)} chunks from {len(state)} files "
        f"({embedded} newly embedded, {reused} unchanged)"
    )


def lexical_scores(corpus, terms):
    """BM25 with positive IDF for environments without rank_bm25."""
    import math
    from collections import Counter

    import numpy as np

    if not corpus:
        return np.array([])
    query = set(terms)
    lengths = np.array([len(row) for row in corpus], dtype=float)
    norm = 1.5 * (0.25 + 0.75 * lengths / max(float(lengths.mean()), 1.0))
    counts = [Counter(word for word in row if word in query) for row in corpus]
    score = np.zeros(len(counts))
    for word in query:
        tf = np.array([c[word] for c in counts], dtype=float)
        df = np.count_nonzero(tf)
        score += (
            math.log1p((len(counts) - df + 0.5) / (df + 0.5)) * 2.5 * tf / (tf + norm)
        )
    return score


def search(query, top):
    import numpy as np

    chunks_path = INDEX / "chunks.jsonl"
    if not chunks_path.exists():
        sys.exit("Index missing. Run: py archive-search.py --build")
    chunks = [
        json.loads(l) for l in chunks_path.read_text(encoding="utf-8").splitlines() if l
    ]
    validate_chunks(
        chunks, json.loads((INDEX / "files.json").read_text(encoding="utf8"))
    )
    if not chunks:
        return
    vecs = np.load(INDEX / "vectors.npy", allow_pickle=False)
    q = embed(embedder(), [query], kind="query")[0]
    scores = vecs @ q
    cand = list(np.argsort(-scores)[:20])
    try:
        corpus = [re.findall(r"\w+", c["text"].lower()) for c in chunks]
        terms = re.findall(r"\w+", query.lower())
        try:
            from rank_bm25 import BM25Okapi

            bm = BM25Okapi(corpus).get_scores(terms)
        except ImportError:
            bm = lexical_scores(corpus, terms)
        cand = list(
            dict.fromkeys(cand + [i for i in np.argsort(-bm)[:20] if bm[i] > 0])
        )
    except Exception as e:
        print(f"BM25 failed ({e})")
    try:
        import urllib.request

        body = json.dumps(
            {
                "model": "qwen3-reranker",
                "query": query,
                "documents": [chunks[i]["text"] for i in cand],
            }
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:8091/v1/rerank",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with gateway_opener().open(req, timeout=600) as r:
            res = json.load(r)["results"]
        order = [
            cand[r["index"]]
            for r in sorted(res, key=lambda x: -x["relevance_score"])[:top]
        ]
        scores = {cand[r["index"]]: r["relevance_score"] for r in res}
        scores = np.array([scores.get(i, 0) for i in range(len(chunks))])
    except Exception as e:
        print(f"Reranking failed ({e}), embedding order:")
        order = cand[:top]
    validate_chunks(
        [chunks[i] for i in order],
        json.loads((INDEX / "files.json").read_text(encoding="utf8")),
    )
    for rank, i in enumerate(order, 1):
        c = chunks[i]
        print(
            f"\n--- Result {rank} (Score {scores[i]:.3f}) {c['path']}\n{c['text'][:1200]}"
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args()
    if a.stdin:
        search(sys.stdin.read(4096), a.top)
    elif a.build:
        build()
    elif a.query:
        search(a.query, a.top)
    else:
        ap.print_help()


if __name__ == "__main__":
    # Do not add the script folder to sys.path in isolated workers.
    jit = getattr(sys, "_jit", None)
    if not getattr(sys, "_is_gil_enabled", lambda: True)():
        raise SystemExit("The worker requires the GIL")
    if __import__("os").getenv("SUITE_RUNTIME_TRACE") == "1":
        print(
            "worker",
            bool(jit and jit.is_available()),
            bool(jit and jit.is_enabled()),
            "GIL",
            True,
            file=sys.stderr,
        )

    main()
