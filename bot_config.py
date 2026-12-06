"""✏️ 내 데이터 봇 설정 — 최신인공지능 수업 도우미 봇

   이 봇(bot_graph.py · slack_agent_bot.py)은 «무엇을 찾아 답하는 봇인가» 를 전부 여기서 읽습니다.

     ① 내 문서     my_data/  (2~14주차 실습 README · RESULTS — 저장소에는 올리지 않는다)
     ② python build_my_index.py                      → index_my/ 가 생긴다 (임베딩 · 저장)
     ③ python bot_graph.py                           → 터미널에서 먼저 확인
     ④ python slack_agent_bot.py                     → 슬랙에서

  ⚠️ 아래 글자 안에 중괄호 { } 를 쓰지 마세요 — 프롬프트 틀(ChatPromptTemplate)이 변수로 읽습니다.
"""

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ── ① 인덱스 — build_my_index.py 가 만든 폴더 ─────────────────────────────
INDEX = os.getenv("BOT_INDEX", "index_my")
INDEX_DIR = (HERE / INDEX).resolve()

# ── ② 무엇을 하는 봇인가 ──────────────────────────────────────────────
USE_RAG = True   # 수업 자료에서 찾아 답하는 갈래 (② Agentic RAG)
USE_MCP = True   # VRAM 계산 · 복습 할 일 도구 갈래 (③ MCP 도구 + 승인)

BOT_INTRO = "최신인공지능 수업 도우미 봇"
TOPIC = "수업"   # 분류 갈래 이름 (짧게 — «도구» «도움말» «일반» 과 겹치면 안 됨)
TOPIC_DESC = ("최신인공지능 수업(프롬프트 · LangChain · LangSmith · 평가 · MCP · RAG · 분할 · 임베딩 · "
              "LangGraph · 에이전트 · 메모리 · 승인)의 개념이나 실습 방법을 수업 자료에서 찾아봐야 답할 수 있는 질문")
TOPIC_EXAMPLES = [
    "청크 오버랩은 보통 몇 퍼센트로 잡아?",
    "gemma3:4b 는 왜 도구 호출이 안 돼?",
    "interrupt 쓰면 그래프가 어떻게 멈춰?",
]
DOC_NAME = "수업 자료"
REWRITE_HINT = "수업 용어(청크 · 오버랩 · 임베딩 · 리트리버 · 그래프 · 노드 · 체크포인터 · interrupt · MCP 등)"
REWRITE_EXAMPLE = "'그래프 멈추는 거 뭐였지?' → 'LangGraph 의 interrupt 는 무엇이고 어떻게 동작하나요?'"
CITE_EXAMPLE = "13주차_README.md"
TOPIC_HELP = "수업 개념과 실습 방법을 물으면 주차별 README · 실행 결과에서 찾아 출처와 함께 답합니다"

# 터미널 데모 질문 — (스레드, 질문). 같은 스레드에서 이어 묻는 줄을 꼭 넣으세요 (① 기억 확인)
DEMO = [
    ("thread-A", "청크 오버랩은 보통 몇 퍼센트로 잡아?"),
    ("thread-A", "그럼 청크 크기는 얼마가 좋아?"),
    ("thread-B", "안녕하세요!"),
    ("thread-B", "4B 모델 컨텍스트 4096이면 VRAM 얼마나 써?"),
    ("thread-B", "복습 할 일 남겨줘: 12주차 그래프 다시 보기"),
    ("thread-B", "내 복습 할 일 보여줘"),
]


# ── 출처 한 줄 — 슬랙 답 아래 «📚 근거» 에 쓰인다 (10주차 metadata 의 회수) ───────────
def source_label(doc) -> str:
    """metadata 로 «어디서 왔나» 한 줄을 만든다. 예: «청크 크기와 오버랩 · 10주차_README.md»"""
    m = doc.metadata
    head = m.get("article") or m.get("title") or m.get("chapter") or ""
    where = m.get("source", "?")
    if "page" in m:
        where += f" p.{m['page']}"
    if "row" in m:
        where += f" 행{m['row']}"
    return f"{head} · {where}" if head else where
