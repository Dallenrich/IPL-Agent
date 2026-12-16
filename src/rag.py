import sys, json, time, re, os
import numpy as np
import requests
from google import genai
from google.genai import types
from sql_agent import ask_llm  
import hashlib, glob
        # already irukkura Gemini call (retry + temperature 0)

EMBED_MODEL = "gemini-embedding-001"   # model name maaritta ingaye maathunga
RAG_DIR = "data/rag"
CHUNK_SIZE, OVERLAP, TOP_K, MIN_SCORE = 1000, 150, 4, 0.63

# Wikipedia la search panni first result edukkum. Pages list unga ishtam extend pannalam.
TOPICS = [
    "Indian Premier League",
    "2023 Indian Premier League",
    "2024 Indian Premier League",
    "2025 Indian Premier League",
    "2026 Indian Premier League",
    "Impact Player rule IPL",
    "Duckworth–Lewis–Stern method",
    "Super over cricket",
    "Chennai Super Kings",
    "Mumbai Indians",
    "Royal Challengers Bengaluru",
]

client = genai.Client()
HEADERS = {"User-Agent": "ipl-copilot-learning-project/0.1 (personal learning project)"}

# ---------- 1. fetch ----------
PAGES_DIR = f"{RAG_DIR}/pages"

def fetch_wikipedia(query, retries=5):
    os.makedirs(PAGES_DIR, exist_ok=True)
    cache = f"{PAGES_DIR}/{hashlib.md5(query.encode()).hexdigest()}.json"
    if os.path.exists(cache):                      # already download pannirundha disk la irundhu
        with open(cache, encoding="utf-8") as f:
            return json.load(f)

    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrlimit": 1, "prop": "extracts",
        "explaintext": 1, "exlimit": 1, "redirects": 1,
    }
    for attempt in range(retries):
        r = requests.get("https://en.wikipedia.org/w/api.php", params=params,
                         headers=HEADERS, timeout=30)
        if r.status_code == 429:
            wait = 15 * (attempt + 1)
            print(f"  (Wikipedia busy 429, waiting {wait}s...)")
            time.sleep(wait)
            continue
        r.raise_for_status()
        break
    else:
        raise RuntimeError(f"Wikipedia kept returning 429 for '{query}'")

    pages = r.json().get("query", {}).get("pages", {})
    time.sleep(2)                                  # next request ku munnaadi gap
    if not pages:
        return None
    p = next(iter(pages.values()))
    text = re.sub(r"=+\s*(.*?)\s*=+", r"\1", p.get("extract", ""))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    page = {"title": p["title"], "text": text}
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(page, f, ensure_ascii=False)
    return page

# ---------- 2. chunk ----------
def chunk_text(text, size=CHUNK_SIZE, overlap=OVERLAP):
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(". ", start + size // 2, end)   # sentence mudiyura edathula cut
            if cut != -1:
                end = cut + 1
        piece = text[start:end].strip()
        if len(piece) > 100:
            chunks.append(piece)
        if end >= len(text):
            break
        start = end - overlap
    return chunks

# ---------- 3. embed ----------
CACHE_PATH = f"{RAG_DIR}/embed_cache.json"

def embed_texts(texts, task_type, batch=40, pause=30):
    os.makedirs(RAG_DIR, exist_ok=True)
    cache = {}
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, encoding="utf-8") as f:
            cache = json.load(f)

    keys = [hashlib.md5(f"{EMBED_MODEL}|{task_type}|{t}".encode()).hexdigest() for t in texts]
    todo = [i for i, k in enumerate(keys) if k not in cache]
    if len(texts) > 1:
        print(f"  {len(texts) - len(todo)} cached, {len(todo)} to embed")

    for s in range(0, len(todo), batch):
        idx = todo[s:s + batch]
        part = [texts[i] for i in idx]
        for attempt in range(6):
            try:
                res = client.models.embed_content(
                    model=EMBED_MODEL, contents=part,
                    config=types.EmbedContentConfig(task_type=task_type),
                )
                for i, e in zip(idx, res.embeddings):
                    cache[keys[i]] = e.values
                break
            except Exception as e:
                msg = str(e)
                if "429" in msg and attempt < 5:
                    print("  (quota hit, waiting 60s...)")
                    time.sleep(60)
                elif any(c in msg for c in ("500", "503", "UNAVAILABLE")) and attempt < 5:
                    time.sleep(5 * (attempt + 1))
                else:
                    raise
        if len(texts) > 1:                       # progress save (batch build ku mattum)
            with open(CACHE_PATH, "w", encoding="utf-8") as f:
                json.dump(cache, f)
            print(f"  embedded {min(s + batch, len(todo))}/{len(todo)}")
        if s + batch < len(todo):
            time.sleep(pause)

    arr = np.array([cache[k] for k in keys], dtype=np.float32)
    arr /= np.linalg.norm(arr, axis=1, keepdims=True)   # unit length, so dot product = cosine similarity
    return arr

# ---------- build index ----------
def build():
    os.makedirs(RAG_DIR, exist_ok=True)
    chunks, seen = [], set()
    for q in TOPICS:
        page = fetch_wikipedia(q)
        if not page or page["title"] in seen:
            print(f"SKIP  '{q}' (not found / duplicate)")
            continue
        seen.add(page["title"])
        pieces = chunk_text(page["text"])
        print(f"OK    '{q}' -> '{page['title']}' | {len(page['text'])} chars, {len(pieces)} chunks")
        for j, c in enumerate(pieces):
            chunks.append({"id": f"{page['title']}#{j}", "title": page["title"], "text": c})
        time.sleep(0.5)
    for fn in glob.glob("data/docs/*.txt"):
        with open(fn, encoding="utf-8") as f:
            text = f.read()
        title = os.path.splitext(os.path.basename(fn))[0]
        pieces = chunk_text(text)
        print(f"LOCAL '{title}' | {len(text)} chars, {len(pieces)} chunks")
        for j, c in enumerate(pieces):
            chunks.append({"id": f"{title}#{j}", "title": title, "text": c})    
    print(f"\nTotal chunks: {len(chunks)}. Embedding...")
    vecs = embed_texts([c["text"] for c in chunks], "RETRIEVAL_DOCUMENT")
    np.save(f"{RAG_DIR}/vectors.npy", vecs)
    with open(f"{RAG_DIR}/chunks.json", "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False)
    print("Saved index:", vecs.shape)

# ---------- retrieve + answer ----------
_index = {}
def load_index():
    if not _index:
        _index["vecs"] = np.load(f"{RAG_DIR}/vectors.npy")
        with open(f"{RAG_DIR}/chunks.json", encoding="utf-8") as f:
            _index["chunks"] = json.load(f)
    return _index["vecs"], _index["chunks"]

def retrieve(question, k=TOP_K):
    vecs, chunks = load_index()
    qv = embed_texts([question], "RETRIEVAL_QUERY")[0]
    scores = vecs @ qv
    top = np.argsort(-scores)[:k]
    return [(float(scores[i]), chunks[i]) for i in top]

   # 15 questions la tune pannadhu, tiny sample, apram revisit pannunga

def answer_rag(question):
    hits = retrieve(question)
    if hits[0][0] < MIN_SCORE:                       # relevant chunk illa, LLM call skip
        return "I could not find this in the documents.", hits
    context = "\n\n".join(f"[{h['title']}]\n{h['text']}" for _, h in hits)
    prompt = f"""Answer the question using ONLY the context below.
If the context does not contain the answer, say "I could not find this in the documents."
Mention the source page title(s) you used.

Context:
{context}

Question: {question}"""
    return ask_llm(prompt), hits

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build()
    else:
        while True:
            q = input("\nAsk docs (or 'exit'): ").strip()
            if q.lower() == "exit":
                break
            ans, hits = answer_rag(q)
            print("\nRETRIEVED:")
            for s, h in hits:
                print(f"  {s:.3f}  {h['id']}")
            print("\nANSWER:", ans)