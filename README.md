# LLM-QLoRA-paper — 논문 자료 패키지

Tesla P40(Pascal, bf16 없음)에서 QLoRA로 한국어 RAG 응답 모델(Qwen2.5-3B, EXAONE 3.5 7.8B)을
미세조정한 실험의 **논문 초안, 소스코드, 결과, 로그, LoRA 어댑터**를 모아 둔 폴더입니다.

## 폴더 구성

| 경로 | 내용 |
|---|---|
| `QLoRA_P40_논문_초안.docx` | 논문 초안 (Word) |
| `code/` | 학습·평가·병합·변환 스크립트 (아래 표) |
| `code/paper_build/` | 논문 그림·문서를 만든 스크립트 (`make_figs.py`, `make_paper.py`) |
| `results/` | 근거 없는 평가 답변·채점(`cb_*.json`, `judge_out.json`), 공개 벤치마크(`bench_*.json`) |
| `logs/` | 학습·평가·변환 로그 |
| `adapters/` | LoRA 어댑터 (Qwen2.5-3B, EXAONE 3.5 7.8B 2에폭/3에폭) |
| `derived_data/` | 고정 검증 ID(`val_ids.json`), 거절 보강 데이터(`aug_refusals.jsonl`) |
| `figures/` | 논문 그림 PNG 4종 |

## 스크립트

| 파일 | 용도 |
|---|---|
| `qlora_train.py` | 예비 실험 (KoAlpaca 2,000건, 100스텝) |
| `qlora_train2.py` | RAG 데이터 학습 (Qwen) |
| `qlora_train3.py` | 모델 비의존 버전 (`BASE_MODEL`, `TARGETS`, `TRUST_REMOTE_CODE`) — EXAONE 학습에 사용 |
| `qlora_train4.py` | 거절 보강 데이터 + 고정 검증 ID 재학습 (v2, 진행 중) |
| `closedbook_eval.py` / `judge.py` | 근거 없는 평가 생성 / LLM 채점 |
| `ctx_eval.py` / `judge2.py` | 근거 있는 평가(정상·무관 근거) 생성 / 채점 (진행 중) |
| `bench.py` | lm-evaluation-harness (KoBEST, KMMLU, MMLU), 어댑터 on/off |
| `make_aug.py` | 거절 예시 100건 생성 |
| `merge_lora.py`, `build_gguf.sh` | 어댑터 병합 → GGUF f16 → Q4_K_M |
| `exaone_modeling_compat.diff` | EXAONE 3.5 원격 코드 호환 수정(2줄) |
| `run_*.sh` | 작업 연결 스크립트 |

## 포함하지 않은 것

- **원본 학습 데이터셋** (`AI_신뢰성_RAG_QA_학습데이터셋.*`, 지식청크 코퍼스): 저자 PC의 `C:\언어모델 학습\`에만 있습니다.
- **기반 모델 가중치**: Hugging Face에서 받습니다 (`Qwen/Qwen2.5-3B-Instruct`, `LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct`).
- 서버 주소, 키, 비밀번호는 어느 파일에도 넣지 않았습니다.

> 주의: `results/`와 `derived_data/`에는 원본 도서에서 파생된 질문·정답 일부가 들어 있습니다.
> 외부에 공개하기 전에 저작권과 공개 범위를 확인하세요.

## 서버에서 다시 받기

원본은 서버의 `/home/ubuntu/paper_package/` 에 있습니다. (`<SERVER_IP>`는 학습 서버 주소)

```powershell
scp -r -i $env:USERPROFILE\.ssh\exaone_server -P 44000 ubuntu@<SERVER_IP>:/home/ubuntu/paper_package/* .\LLM-QLoRA-paper\
```

진행 중인 실험(`ctx_v1.json`, `qlora_exaone_v2.log`, `ctx_v2.json`, `judge_v1.json`, `judge_v2.json`, `gguf/`)은
완료되면 서버의 홈 디렉터리(`/home/ubuntu/`)에 생성됩니다.

## 환경

Python 3.10.12, PyTorch 2.7.1+cu118, transformers 5.20.2, PEFT 0.21.2, bitsandbytes 0.50.2,
datasets 5.1.0, accelerate 1.15.0, lm-evaluation-harness 0.4.13, llama.cpp 커밋 `2cbca38`.
