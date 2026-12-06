# 요구사항 명세 — 최신인공지능 수업 도우미 봇

## 대상 문서 / 데이터

- 무엇을: 최신인공지능 수업 2~14주차 실습 코드 폴더의 `README.md` · `RESULTS.md`
- 몇 건: 파일 16개 → Document 151개 → 청크 311개
- 형식: Markdown
- 어디서 구하는가: 수업 실습 저장소의 `{N}week/code/` (2~7주차) · `{N}week_new/code/` (9~14주차). 강의 자료라 GitHub 에는 올리지 않는다.
- MCP 가 다루는 데이터: 모델 크기(B) · 컨텍스트(`calc_vram` 입력값), `todos.json`(복습 할 일 — 실행 중 생성, 저장소 제외)

| 파일 | 내용 |
|---|---|
| `02~07주차_README.md` | 임베딩 · LangChain 기초 · 로컬 모델 · 프롬프트 · LangSmith · 평가 |
| `05 · 06 · 07 · 09주차_RESULTS.md` | 실습 실행 기록 |
| `09~14주차_README.md` | MCP · RAG(분할 · 임베딩 · 검색 · 인용) · LangGraph · 에이전트 · 메모리 · 승인 |

## 분할·메타데이터 설계

- 분할 방식: **2단 (구조 → 재귀)** → 이유: MD 를 `## 제목` 마다 먼저 나눠 의미 단위를 지키고(구조 기반), 500자를 넘는 절만 재귀 분할한다.
- `chunk_size` / `chunk_overlap`: 500 / 50 (10%) — 한국어 구분자 `["\n\n", "\n", "다. ", ". ", " ", ""]` 추가
- 심은 메타데이터: `source`(파일 이름) / `title`(`##` 제목) / `chunk_id`
  - 11주차에서 쓰려던 것: 출처 표기(`source` · `title`) → 슬랙 답 아래 «📚 근거»
  - 안 심은 것: `page`(MD 라 없음), `year`(전부 2026)

## 처리 흐름

```
슬랙 @봇 질문 → contextualize(후속 질문 풀기) → classify(수업 / 도구 / 도움말 / 일반)
   ├ 수업  → search → grade → answer (필요하면 rewrite → search) → 슬랙 답 + 📚 근거
   ├ 도구  → tool_agent(llama3.2:3b) → tools (add_todo 는 ⏸ 승인) → tool_answer → 슬랙 답
   ├ 도움말 → 정해진 글
   └ 일반  → general
```

- 처리 방식: RAG + MCP 둘 다 → 나누는 기준: «수업 개념 질문은 RAG, 계산·저장 요청은 MCP» (classify 가 갈림)
- MCP 도구 목록: `calc_vram` / `list_todos` / `add_todo` (도구 호출 지원 모델 `llama3.2:3b` ○ · `gemma3:4b` ✕)
- 검색 전략: 기본 유사도 검색(Agentic RAG 의 grade · rewrite 로 보완)
- 분기·순환이 필요한가: 필요 — 분류 분기, 재검색 순환, 승인 중단

## 관측

- LangSmith 추적은 요건에서 빠져 적용하지 않는다.

## 하드웨어 확인

- 목표 환경: **VRAM 8GB**
- 합계 계산: ≒ 5.6 GB (README 3번과 동일 — 어림값)
- [ ] 8GB VRAM 실측 — 개발 PC 에는 GPU 가 없어 `ollama ps` 가 `100% CPU` (`qwen3-embedding:0.6b` 1.2 GB). 실습실 PC 에서 세 모델을 올려 확인: TODO(직접 기입)

## 범위 밖 (안 하는 것)

- 수업 PPT · PDF · 영상 자료 검색 (코드 폴더의 README · RESULTS 만)
- 여러 사용자 동시 사용 · 봇을 껐다 켜도 이어지는 기억(영구 저장)
- 복습 할 일 수정 · 삭제 도구, 외부 일정 앱 연동
- 12B 이상 모델 · 상용 API 호출
