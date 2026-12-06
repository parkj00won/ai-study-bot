"""슬랙 E2E 자동 테스트 — 사용자 토큰으로 테스트 채널에 «@봇 질문» 을 실제로 올리고, 스레드에 달린 봇의 답을 읽어 확인한다.

   준비 (.env 또는 환경변수 — 값은 채팅·코드에 적지 않는다)
       TEST_SLACK_USER_TOKEN=xoxp-...   사용자 토큰 (chat:write · channels:history [비공개면 groups:history])
       TEST_SLACK_CHANNEL=C0123456789   테스트 전용 채널 ID (봇이 초대돼 있어야 함)
       BOT_USER_ID=U0123456789          (선택) 봇의 사용자 ID — 없으면 SLACK_BOT_TOKEN 으로 auth.test 해서 알아낸다

   먼저 켜 둘 것:  ollama · python slack_agent_bot.py   (python build_my_index.py 로 index_my/ 가 있어야 함)
   실행:           python test_slack_e2e.py
   결과:           터미널 PASS/FAIL + test_slack_results.md  (README 7번 표 · 슬랙 캡처 03 은 채널 화면을 직접 캡처)

   ⚠️ 테스트 채널에 실제 메시지가 본인 이름으로 올라갑니다. add_todo 승인 테스트로 «TEST-승인» 할 일이 todos.json 에 남습니다.
"""
import os
import sys
import time
from pathlib import Path

from slack_sdk import WebClient

HERE = Path(__file__).parent
TIMEOUT = 240  # 소형 모델 · 첫 로딩 시간을 감안


def load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for p in (HERE / ".env", HERE.parent / ".env"):
        if p.exists():
            load_dotenv(p)


load_env()
USER_TOKEN = os.getenv("TEST_SLACK_USER_TOKEN", "")
CHANNEL = os.getenv("TEST_SLACK_CHANNEL", "")
if not USER_TOKEN.startswith("xoxp-") or not CHANNEL:
    raise SystemExit("TEST_SLACK_USER_TOKEN(xoxp-) 과 TEST_SLACK_CHANNEL 을 .env 에 설정하세요.")

user = WebClient(token=USER_TOKEN)
BOT = os.getenv("BOT_USER_ID", "")
if not BOT and os.getenv("SLACK_BOT_TOKEN"):
    BOT = WebClient(token=os.environ["SLACK_BOT_TOKEN"]).auth_test()["user_id"]
if not BOT:
    raise SystemExit("BOT_USER_ID 를 .env 에 적거나 SLACK_BOT_TOKEN 을 설정하세요.")

rows: list[dict] = []


def send(text: str, thread_ts: str | None = None) -> str:
    """«@봇 text» 를 올리고 메시지 ts 를 돌려준다. thread_ts 가 있으면 그 스레드에."""
    r = user.chat_postMessage(channel=CHANNEL, thread_ts=thread_ts, text=f"<@{BOT}> {text}")
    return r["ts"]


def wait_reply(root_ts: str, after_ts: str) -> str:
    """root_ts 스레드에서 after_ts 이후 봇의 «최종» 답(⏳ 자리표시가 아닌 것)을 기다린다."""
    end = time.time() + TIMEOUT
    while time.time() < end:
        msgs = user.conversations_replies(channel=CHANNEL, ts=root_ts, limit=200)["messages"]
        bot_msgs = [m for m in msgs if m.get("user") == BOT and float(m["ts"]) > float(after_ts)]
        done = [m for m in bot_msgs if not m.get("text", "").startswith("⏳")]
        if done:
            return done[-1]["text"]
        time.sleep(3)
    return "(시간 초과 — 봇이 켜져 있는지 · Ollama 가 떠 있는지 확인)"


def ask(text: str, thread_ts: str | None = None) -> tuple[str, str]:
    """새 스레드(또는 기존 스레드)에 질문 → (스레드 root ts, 봇 답)."""
    ts = send(text, thread_ts)
    root = thread_ts or ts
    return root, wait_reply(root, ts)


def check(name, kind, q, reply, ok, note=""):
    rows.append({"name": name, "kind": kind, "q": q, "ok": ok, "ans": reply.replace("\n", " ")[:90], "note": note})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {q}\n       {reply[:100]!r}  {note}")


def has_src(t):
    return "📚" in t


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    # 도움말 — 봇이 살아 있는지 먼저 (LLM 없이 즉시)
    _, t = ask("도움말")
    check("연결(도움말)", "연결", "도움말", t, "입니다" in t and "시간 초과" not in t, "스레드 답이 와야 함")
    if "시간 초과" in t:
        print("봇이 응답하지 않아 중단합니다."); return

    # RAG
    q = "청크 오버랩은 보통 몇 퍼센트로 잡아?"
    root, t = ask(q)
    check("RAG 표준", "표준", q, t, has_src(t), "📚 근거")
    q = "임베딩 모델 고를 때 뭐 봐야 돼?"
    _, t = ask(q)
    check("RAG 구어체", "구어체 · 줄임말", q, t, has_src(t), "📚 근거")
    q = "RAG 에서 검색 결과 평가는 어떻게 해?"
    _, t = ask(q)
    check("RAG 표준2", "표준", q, t, has_src(t), "📚 근거")

    # 같은 스레드 이어 묻기 vs 새 스레드
    q = "그럼 청크 크기는 얼마가 좋아?"
    _, t = ask(q, thread_ts=root)
    check("이어 묻기(같은 스레드)", "이어 묻기", q, t, has_src(t), "앞 질문(오버랩)을 이어받아 청크 관련 근거")
    _, t = ask(q)
    check("이어 묻기(새 스레드)", "이어 묻기", q, t, True, "수동 확인: 앞 맥락 없이 엉뚱/되묻기면 정상 (기억은 스레드별)")

    # 자료에 없는 것 · 잡담
    q = "수업에서 배운 양자컴퓨터 오류 정정 코드 설명해 줘"
    _, t = ask(q)
    check("자료에 없는 것", "자료에 없는 것", q, t, "찾지 못" in t, "«찾지 못했습니다» 라고 했나")
    q = "안녕하세요!"
    _, t = ask(q)
    check("잡담(검색 없음)", "잡담", q, t, not has_src(t) and "search" not in t, "📚 근거 없음")

    # MCP
    q = "4B 모델 컨텍스트 4096이면 VRAM 얼마나 써?"
    _, t = ask(q)
    check("MCP calc_vram", "도구", q, t, "GB" in t and "tools" in t, "경로에 tools · GB 포함")

    # 승인: 거부 → 저장 안 됨 / 승인 → 저장됨
    q = "복습 할 일 남겨줘: TEST-거부"
    root, t = ask(q)
    waiting = "⏸" in t
    _, t2 = ask("거부", thread_ts=root)
    _, lst = ask("내 복습 할 일 보여줘")
    check("승인 거부", "승인", q, t2, waiting and "TEST-거부" not in lst, "⏸ → 거부 → 목록에 없음")

    q = "복습 할 일 남겨줘: TEST-승인"
    root, t = ask(q)
    waiting = "⏸" in t
    _, t2 = ask("승인", thread_ts=root)
    _, lst = ask("내 복습 할 일 보여줘")
    check("승인 승인", "승인", q, t2, waiting and "TEST-승인" in lst, "⏸ → 승인 → 목록에 있음 (본인 토큰이라 허용)")

    lines = ["| # | 테스트 | 종류 | 질문 | 결과 | 봇의 답(90자) | 메모 |", "|---|---|---|---|---|---|---|"]
    for i, x in enumerate(rows, 1):
        lines.append(f"| {i} | {x['name']} | {x['kind']} | {x['q']} | {'○' if x['ok'] else '×'} | {x['ans']} | {x['note']} |")
    (HERE / "test_slack_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{sum(x['ok'] for x in rows)}/{len(rows)} PASS — test_slack_results.md 저장")


if __name__ == "__main__":
    main()
