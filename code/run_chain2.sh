#!/bin/bash
# wait for step-1 eval (pid $1) -> judge -> retrain with refusal data -> eval v2 -> judge -> GGUF
while kill -0 "$1" 2>/dev/null; do sleep 30; done
cd $HOME && source $HOME/gpu-env/bin/activate
python3 judge2.py ctx_v1.json judge_v1.json > judge_v1.log 2>&1
export CUDA_VISIBLE_DEVICES=1 HF_HOME=$HOME/hf-cache HF_HUB_OFFLINE=1
P=$HOME/models-src/exaone-3.5-7.8b-patched
BASE_MODEL=$P TRUST_REMOTE_CODE=1 TARGETS=q_proj,k_proj,v_proj,out_proj,c_fc_0,c_fc_1,c_proj \
 EPOCHS=2 OUT=$HOME/qlora-trai-exaone-v2 python qlora_train4.py > qlora_exaone_v2.log 2>&1
BASE_MODEL=$P TRUST_REMOTE_CODE=1 ADAPTER=$HOME/qlora-trai-exaone-v2/adapter WITH_BASE=0 OUTFILE=$HOME/ctx_v2.json python ctx_eval.py > ctx_v2.log 2>&1
unset CUDA_VISIBLE_DEVICES
python3 judge2.py ctx_v2.json judge_v2.json > judge_v2.log 2>&1
$HOME/build_gguf.sh $HOME/qlora-trai-exaone-v2/adapter exaone78-v2 > build_gguf_v2.log 2>&1
echo CHAIN2_DONE > chain2.done
