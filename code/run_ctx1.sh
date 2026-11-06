#!/bin/bash
cd $HOME && source $HOME/gpu-env/bin/activate
export CUDA_VISIBLE_DEVICES=1 HF_HOME=$HOME/hf-cache HF_HUB_OFFLINE=1
BASE_MODEL=$HOME/models-src/exaone-3.5-7.8b-patched TRUST_REMOTE_CODE=1 ADAPTER=$HOME/qlora-trai-exaone/checkpoint-58 \
 WITH_BASE=1 OUTFILE=$HOME/ctx_v1.json python ctx_eval.py > ctx_v1.log 2>&1
