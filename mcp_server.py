"""MCP 서버 — 수업 도우미 봇이 쓰는 도구 세 개 (FastMCP)

   9주차 mcp_test/mcp_server.py 와 같은 모양입니다.  @mcp.tool 을 붙이면 MCP 도구가 됩니다.

       도구          하는 일                                         승인
       calc_vram     모델 크기(B) · 컨텍스트로 필요 VRAM 어림 (읽기)    필요 없음
       list_todos    복습 할 일 목록 보기 (읽기)                       필요 없음
       add_todo      복습 할 일 하나 저장 (쓰기)                       ⏸ 필요 — bot_graph.DANGEROUS

   ★ 승인(interrupt)은 이 서버가 아니라 봇 그래프(bot_graph.py 의 tools 노드)에서 겁니다.
     MCP 서버는 «무엇을 할 수 있나» 만 내놓고, «해도 되나» 는 봇이 사람에게 묻습니다 (9주차 방어 ④).

   calc_vram 의 계산식은 4주차 vram_calc.py 와 같습니다 (가중치 + KV 캐시 + 오버헤드, 어림값).
   할 일은 이 폴더의 todos.json 에 저장됩니다 (없으면 처음 쓸 때 만들어집니다).

  ⚠️ 이 파일은 직접 실행하지 않습니다. bot_graph.py 가 자식 프로세스로 띄우고, 끝나면 종료합니다.
  ⚠️ 이 파일에서는 print() 를 쓰지 않습니다 — stdio 전송은 표준출력이 곧 통신 통로입니다 (9주차).
"""

import json
from datetime import datetime
from pathlib import Path

from fastmcp import FastMCP

TODOS = Path(__file__).with_name("todos.json")

# 4주차 vram_calc.py 와 같은 상수 (어림값)
VRAM_GB = 8.0
EFFECTIVE_BITS = 4.5       # Q4_K_M 의 실효 비트 — 4 가 아니라 약 4.5
KV_GB_PER_B_PER_K = 0.0125  # 파라미터 1B · 컨텍스트 1K 당 KV 캐시 (GB)
OVERHEAD_GB = 0.7

mcp = FastMCP("study-helper")


def _load() -> list[dict]:
    if not TODOS.exists():
        return []
    return json.loads(TODOS.read_text(encoding="utf-8"))


def _save(items: list[dict]) -> None:
    TODOS.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


@mcp.tool
def calc_vram(params_b: float, context_tokens: int = 4096) -> str:
    """모델 크기(params_b, 단위 B)와 컨텍스트 길이(context_tokens, 토큰 수)로 필요한 VRAM(GB)을 어림 계산한다.
    예: 4B 모델, 컨텍스트 4096 → params_b=4, context_tokens=4096. 8GB 에 올라가는지 판정도 알려 준다."""
    weights = params_b * EFFECTIVE_BITS / 8
    kv = params_b * (context_tokens / 1024) * KV_GB_PER_B_PER_K
    total = weights + kv + OVERHEAD_GB
    if total <= VRAM_GB * 0.8:
        verdict = "가능 (여유 있음)"
    elif total <= VRAM_GB * 1.1:
        verdict = "경계 (넘치기 쉬움 — 일부 레이어가 CPU 로 밀릴 수 있음)"
    else:
        verdict = "초과 (CPU 분산으로 수 배 느려짐)"
    return (f"{params_b}B · 컨텍스트 {context_tokens}: 가중치 {weights:.1f}GB + KV {kv:.1f}GB + "
            f"오버헤드 {OVERHEAD_GB}GB = 합계 {total:.1f}GB → 8GB 기준 {verdict} (어림값)")


@mcp.tool
def list_todos() -> str:
    """저장된 복습 할 일 목록을 번호와 함께 보여 준다."""
    items = _load()
    if not items:
        return "저장된 복습 할 일이 없습니다."
    return "\n".join(f"{n['id']}. {n['text']}  ({n['at']})" for n in items)


@mcp.tool
def add_todo(text: str) -> str:
    """복습 할 일 하나를 저장한다. text 는 저장할 내용이다."""
    items = _load()
    new_id = max((n["id"] for n in items), default=0) + 1
    items.append({"id": new_id, "text": text, "at": datetime.now().strftime("%m-%d %H:%M")})
    _save(items)
    return f"{new_id}번 복습 할 일을 저장했습니다: {text}"


if __name__ == "__main__":
    mcp.run(show_banner=False)
