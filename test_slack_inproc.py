"""슬랙 채널 테스트 (사용자 토큰 없이) — 봇의 answer() 핸들러를 직접 호출한다.

   · 질문은 봇 토큰으로 «🧪 자동 테스트 질문» 루트 메시지로 채널에 올리고,
   · 그 스레드에 봇이 실제로 «⏳ → 답 + 📚 근거» 를 올린다 (슬랙 캡처 03 용 화면이 채널에 남는다).
   · 슬랙은 앱 자신의 메시지 이벤트를 보내 주지 않으므로, 이벤트 수신(Socket Mode)만 건너뛰고
     같은 코드(slack_agent_bot.answer · Brain · 승인 흐름)를 그대로 태운다.

   실행:  python test_slack_inproc.py        (ollama 켜져 있고 index_my/ 있어야 함 · 다른 봇 프로세스가 떠 있어도 무방)
   결과:  터미널 PASS/FAIL + test_slack_results.md
   ⚠️ 채널(.env SLACK_CHANNEL)에 메시지가 올라갑니다. «TEST-승인» 할 일이 todos.json 에 남습니다.
"""
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.stdout.reconfigure(encoding="utf-8")

import slack_agent_bot as sab  # noqa: E402  (load_dotenv 포함 — Socket Mode 는 시작하지 않는다)
from bot_graph import Brain  # noqa: E402

CHANNEL = os.environ.get("SLACK_CHANNEL", "")
FAKE_USER = "UAUTOTEST"  # 요청한 사람 = 승인하는 사람 (같은 값이라야 승인이 통과)
rows: list[dict] = []


class Spy:
    """봇이 쓰는 client 를 감싸서 «최종으로 올라간 글» 을 기록한다 (slack 에는 그대로 전달)."""

    def __init__(self, client):
        self._c, self.last = client, ""

    def chat_postMessage(self, **kw):
        if not kw.get("text", "").startswith("⏳"):
            self.last = kw["text"]
        return self._c.chat_postMessage(**kw)

    def chat_update(self, **kw):
        self.last = kw["text"]
        return self._c.chat_update(**kw)

    def __getattr__(self, n):
        return getattr(self._c, n)


def ask(text: str, root: str | None = None) -> tuple[str, str]:
    """root 가 없으면 새 스레드(루트 메시지를 올림). (루트 ts, 봇의 최종 글) 을 돌려준다."""
    client = sab.app.client
    if root is None:
        r = client.chat_postMessage(channel=CHANNEL, text=f"🧪 *자동 테스트 질문* — {text}")
        root, channel = r["ts"], r["channel"]
    else:
        channel = ROOT_CH[0]
        client.chat_postMessage(channel=channel, thread_ts=root, text=f"🧪 *이어서* — {text}")
    ROOT_CH[0] = channel
    spy = Spy(client)
    ev = {"channel": channel, "ts": root, "thread_ts": root, "user": FAKE_USER, "text": f"<@BOT> {text}"}
    sab.answer(ev, spy)
    return root, spy.last


ROOT_CH = [""]


def check(name, kind, q, reply, ok, note=""):
    rows.append({"name": name, "kind": kind, "q": q, "ok": ok, "ans": reply.replace("\n", " ")[:90], "note": note})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {q}\n       {reply[:110]!r}  {note}", flush=True)


def has_src(t):
    return "📚" in t


def main() -> None:
    sab.brain = Brain(use_mcp=True).start()
    print("MCP 도구:", sab.brain.tool_names, flush=True)
    try:
        _, t = ask("도움말")
        check("도움말", "연결", "도움말", t, "입니다" in t, "LLM 없이 즉시")

        q = "청크 오버랩은 보통 몇 퍼센트로 잡아?"
        root, t = ask(q)
        check("RAG 표준", "표준", q, t, has_src(t), "📚 근거")
        q = "임베딩 모델 고를 때 뭐 봐야 돼?"
        _, t = ask(q)
        check("RAG 구어체", "구어체 · 줄임말", q, t, has_src(t), "📚 근거")
        q = "RAG 에서 검색 결과 평가는 어떻게 해?"
        _, t = ask(q)
        check("RAG 표준2", "표준", q, t, has_src(t), "📚 근거")

        q = "그럼 청크 크기는 얼마가 좋아?"
        _, t = ask(q, root)
        check("이어 묻기(같은 스레드)", "이어 묻기", q, t, has_src(t), "앞 질문(오버랩)을 이어받아 청크 근거")
        _, t = ask(q)
        check("이어 묻기(새 스레드)", "이어 묻기", q, t, True, "수동 확인: 앞 맥락 없음 — 엉뚱하거나 되묻기면 정상")

        q = "수업에서 배운 양자컴퓨터 오류 정정 코드 설명해 줘"
        _, t = ask(q)
        check("자료에 없는 것", "자료에 없는 것", q, t, "찾지 못" in t, "«찾지 못했습니다» 라고 했나")
        q = "안녕하세요!"
        _, t = ask(q)
        check("잡담(검색 없음)", "잡담", q, t, not has_src(t), "📚 근거 없음")

        q = "4B 모델 컨텍스트 4096이면 VRAM 얼마나 써?"
        _, t = ask(q)
        check("MCP calc_vram", "도구", q, t, "GB" in t and "tools" in t, "경로에 tools · GB")

        q = "복습 할 일 남겨줘: TEST-거부"
        root, t = ask(q)
        waiting = "⏸" in t
        _, t2 = ask("거부", root)
        _, lst = ask("내 복습 할 일 보여줘")
        check("승인 거부", "승인", q, t2, waiting and "TEST-거부" not in lst, "⏸ → 거부 → 목록에 없음")

        q = "복습 할 일 남겨줘: TEST-승인"
        root, t = ask(q)
        waiting = "⏸" in t
        _, t2 = ask("승인", root)
        _, lst = ask("내 복습 할 일 보여줘")
        check("승인 승인", "승인", q, t2, waiting and "TEST-승인" in lst, "⏸ → 승인 → 목록에 있음")
    finally:
        sab.brain.close()
        lines = ["| # | 테스트 | 종류 | 질문 | 결과 | 봇의 답(90자) | 메모 |", "|---|---|---|---|---|---|---|"]
        for i, x in enumerate(rows, 1):
            lines.append(f"| {i} | {x['name']} | {x['kind']} | {x['q']} | {'○' if x['ok'] else '×'} | {x['ans']} | {x['note']} |")
        (HERE / "test_slack_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n{sum(x['ok'] for x in rows)}/{len(rows)} PASS — test_slack_results.md 저장", flush=True)


if __name__ == "__main__":
    main()
