# adapters

`adapter_model.safetensors` (LoRA 가중치, 120~168MB)는 GitHub의 파일 크기 제한(100MB) 때문에 저장소에 넣지 않았습니다.
`adapter_config.json`만 포함되어 있습니다. 가중치는 로컬 압축 파일(LLM-QLoRA-paper.zip) 또는 서버의
`/home/ubuntu/paper_package/adapters/`에 있습니다. 공개가 필요하면 GitHub Releases(파일당 2GB)나 Hugging Face Hub에 올리세요.

| 폴더 | 기반 모델 | 비고 |
|---|---|---|
| qwen2.5-3b | Qwen/Qwen2.5-3B-Instruct | 3에폭 |
| exaone3.5-7.8b-epoch2 | LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct | 2에폭 체크포인트(검증 loss 최저) |
| exaone3.5-7.8b-epoch3 | 위와 동일 | 3에폭 최종 |
