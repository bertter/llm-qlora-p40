#!/bin/bash
# wait for the Qwen run (pid in $1) to finish, then train EXAONE 3.5 7.8B on GPU1 with the same data/settings
while kill -0 "$1" 2>/dev/null; do sleep 20; done
cd $HOME && source $HOME/gpu-env/bin/activate
export CUDA_VISIBLE_DEVICES=1 HF_HOME=$HOME/hf-cache HF_HUB_OFFLINE=1
export BASE_MODEL=LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct TRUST_REMOTE_CODE=1
export TARGETS=q_proj,k_proj,v_proj,out_proj,c_fc_0,c_fc_1,c_proj OUT=$HOME/qlora-trai-exaone
python qlora_train3.py > qlora_exaone.log 2>&1
