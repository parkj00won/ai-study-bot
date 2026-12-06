"""봇 자동 테스트 — 슬랙 봇이 쓰는 Brain.ask / resume 을 그대로 호출한다 (슬랙 없이 같은 경로 검증).

   실행 (Ollama 가 켜져 있고 index_my/ 가 만들어진 뒤, MCP 포함):
       python test_bot.py
   결과: 터미널 PASS/FAIL + test_results.md (README 7번 테스트표에 옮겨 쓸 수 있는 표)

   ⚠️ add_todo 승인 테스트가 todos.json 을 잠깐 바꿉니다 — 끝나면 원래대로 되돌립니다.
   ⚠️ 모델 답은 실행마다 달라서 FAIL 이 나도 «틀린 답 찾기» 에 쓸 수 있습니다 (README 6번).
"""
import sys
import time
from pathlib import Path

import bot_config as C
from bot_graph import Brain

HERE = Path(__file__).parent
TODOS = HERE / "todos.json"
rows: list[dict] = []


def check(name, kind, q, r, ok, note=""):
    ans = (r.get("answer") or (r.get("approval") or {}).get("message") or "").replace("\n", " ")
    rows.append({"name": name, "kind": kind, "q": q, "ok": ok, "route": r.get("route", ""),
                 "path": " → ".join(r.get("path", [])), "ans": ans[:80],
                 "src": " / ".join(r.get("sources", []))[:80], "note": note})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {q}\n       경로: {rows[-1]['path']}  {note}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    backup = TODOS.read_bytes() if TODOS.exists() else None
    brain = Brain(use_mcp=True).start()
    t = str(int(time.time()))  # 매 실행마다 새 스레드
    try:
        # ── RAG ──
        q = "청크 오버랩은 보통 몇 퍼센트로 잡아?"
        r = brain.ask(f"{t}-a", q, "test")
        check("RAG 표준", "표준", q, r, r["status"] == "done" and bool(r["sources"]), "📚 근거 있어야 함")

        q = "임베딩 모델 고를 때 뭐 봐야 돼?"
        r = brain.ask(f"{t}-b", q, "test")
        check("RAG 구어체", "구어체 · 줄임말", q, r, bool(r["sources"]), "📚 근거 있어야 함")

        # ── 기억: 같은 스레드 이어 묻기 vs 다른 스레드 ──
        q1, q2 = "청크 크기는 몇 자로 해?", "그럼 오버랩은?"
        brain.ask(f"{t}-c", q1, "test")
        r = brain.ask(f"{t}-c", q2, "test")
        check("기억(같은 스레드)", "이어 묻기", q2, r,
              r["standalone"].strip() != q2 and r["n_messages"] > 2, f"standalone={r['standalone'][:40]!r}")
        r = brain.ask(f"{t}-other", q2, "test")
        check("기억(다른 스레드)", "이어 묻기", q2, r,
              r["standalone"].strip() == q2 or r["n_messages"] <= 2, "앞 질문을 이어받지 못해야 정상")

        # ── 자료에 없는 것 ──
        q = "오늘 서울 날씨 어때?"
        r = brain.ask(f"{t}-d", q, "test")
        check("자료 없음/일반", "자료에 없는 것", q, r, not r["sources"], "근거 없이 답하거나 «찾지 못했습니다»")
        q = "수업에서 배운 양자컴퓨터 오류 정정 코드 설명해 줘"
        r = brain.ask(f"{t}-e", q, "test")
        check("자료 없음/수업형", "자료에 없는 것", q, r, "찾지 못" in r.get("answer", ""), "«찾지 못했습니다» 라고 했나")

        # ── 검색 판단: 인사는 검색 없이 ──
        q = "안녕하세요!"
        r = brain.ask(f"{t}-f", q, "test")
        check("검색 판단(인사)", "잡담", q, r, "search" not in r["path"] and not r["sources"], "search 노드 없어야 함")

        # ── MCP ──
        q = "4B 모델 컨텍스트 4096이면 VRAM 얼마나 써?"
        r = brain.ask(f"{t}-g", q, "test")
        check("MCP calc_vram", "도구", q, r, "tools" in r["path"] and "GB" in r.get("answer", ""), "tools 노드 + GB 포함")

        q = "내 복습 할 일 보여줘"
        r = brain.ask(f"{t}-h", q, "test")
        check("MCP list_todos", "도구", q, r, "tools" in r["path"] and r["status"] == "done", "읽기 도구는 승인 없이")

        # ── 승인(HITL): 거부 → 저장 안 됨, 승인 → 저장됨 ──
        q = "복습 할 일 남겨줘: TEST-거부"
        r = brain.ask(f"{t}-i", q, "test")
        waiting = r["status"] == "waiting"
        if waiting:
            r = brain.resume(f"{t}-i", "reject")
        saved = TODOS.exists() and "TEST-거부" in TODOS.read_text(encoding="utf-8")
        check("승인 거부", "승인", q, r, waiting and not saved, "⏸ 후 reject → 저장 안 됨")

        q = "복습 할 일 남겨줘: TEST-승인"
        r = brain.ask(f"{t}-j", q, "test")
        waiting = r["status"] == "waiting"
        if waiting:
            r = brain.resume(f"{t}-j", "approve")
        saved = TODOS.exists() and "TEST-승인" in TODOS.read_text(encoding="utf-8")
        check("승인 승인", "승인", q, r, waiting and saved, "⏸ 후 approve → 저장됨")
    finally:
        brain.close()
        if backup is None:
            TODOS.unlink(missing_ok=True)
        else:
            TODOS.write_bytes(backup)

    lines = ["| # | 테스트 | 종류 | 질문 | 결과 | 경로 | 답(80자) | 📚 근거 | 메모 |", "|---|---|---|---|---|---|---|---|---|"]
    for i, x in enumerate(rows, 1):
        lines.append(f"| {i} | {x['name']} | {x['kind']} | {x['q']} | {'○' if x['ok'] else '×'} | {x['path']} | "
                     f"{x['ans']} | {x['src']} | {x['note']} |")
    (HERE / "test_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    n = sum(x["ok"] for x in rows)
    print(f"\n{n}/{len(rows)} PASS — test_results.md 저장")


if __name__ == "__main__":
    main()
