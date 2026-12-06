"""실험 — 청크 크기 500/50(기준) vs 1000/100: 같은 질문의 검색 상위 3개를 나란히 (LLM 없이 검색만)

   python exp_chunk.py        → index_exp/ 를 만들고(기준 index_my/ 는 그대로) 비교표를 exp_out.txt 에 저장
"""
import sys

import build_my_index as B
from faiss_io import load_index
from langchain_ollama import OllamaEmbeddings

sys.stdout.reconfigure(encoding="utf-8")
QUESTIONS = [
    "청크 오버랩은 보통 몇 퍼센트로 잡아?",
    "청크 크기는 얼마가 좋아?",
    "임베딩 모델 고를 때 뭐 봐야 돼?",
    "RAG 에서 검색 결과 평가는 어떻게 해?",
]

B.CHUNK_SIZE, B.CHUNK_OVERLAP = 1000, 100
sys.argv = ["build_my_index.py", "--out", "index_exp"]
B.main()  # 1000/100 으로 index_exp/ 생성

emb = OllamaEmbeddings(model=B.EMBED_MODEL)
base, exp = load_index(B.HERE / "index_my", emb), load_index(B.HERE / "index_exp", emb)
for q in QUESTIONS:
    print(f"\nQ: {q}")
    for name, st in (("500/50 ", base), ("1000/100", exp)):
        hits = st.similarity_search_with_score(q, k=3)
        print(f"  [{name}] " + " | ".join(f"{d.metadata.get('source')}·{d.metadata.get('title')} ({s:.2f}, {len(d.page_content)}자)" for d, s in hits))
