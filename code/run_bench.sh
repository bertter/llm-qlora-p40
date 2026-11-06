#!/bin/bash
while kill -0 "$1" 2>/dev/null; do sleep 30; done
cd $HOME && source $HOME/gpu-env/bin/activate
export CUDA_VISIBLE_DEVICES=1 HF_HOME=$HOME/hf-cache
BASE_MODEL=Qwen/Qwen2.5-3B-Instruct ADAPTER=$HOME/qlora-trai/adapter OUTFILE=$HOME/bench_qwen.json python bench.py > bench_qwen.log 2>&1
BASE_MODEL=$HOME/models-src/exaone-3.5-7.8b-patched TRUST_REMOTE_CODE=1 ADAPTER=$HOME/qlora-trai-exaone/checkpoint-58 OUTFILE=$HOME/bench_exaone.json python bench.py > bench_exaone.log 2>&1
