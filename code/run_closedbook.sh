#!/bin/bash
cd $HOME && source $HOME/gpu-env/bin/activate
export CUDA_VISIBLE_DEVICES=1 HF_HOME=$HOME/hf-cache HF_HUB_OFFLINE=1
BASE_MODEL=Qwen/Qwen2.5-3B-Instruct ADAPTER=$HOME/qlora-trai/adapter OUTFILE=$HOME/cb_qwen.json python closedbook_eval.py > cb_qwen.log 2>&1
BASE_MODEL=$HOME/models-src/exaone-3.5-7.8b-patched TRUST_REMOTE_CODE=1 ADAPTER=$HOME/qlora-trai-exaone/checkpoint-58 OUTFILE=$HOME/cb_exaone.json python closedbook_eval.py > cb_exaone.log 2>&1
