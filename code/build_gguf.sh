#!/bin/bash
# usage: build_gguf.sh <adapter_dir> <name>   (CPU only: merge -> f16 gguf -> Q4_K_M)
set -e
AD=$1; NAME=$2
cd $HOME && source $HOME/gpu-env/bin/activate
export CUDA_VISIBLE_DEVICES="" HF_HOME=$HOME/hf-cache HF_HUB_OFFLINE=1
if [ ! -x $HOME/llama.cpp/build/bin/llama-quantize ]; then
  export PATH=$HOME/cuda-11.8/bin:$PATH LD_LIBRARY_PATH=$HOME/cuda-11.8/lib64
  cmake --build $HOME/llama.cpp/build --target llama-quantize -j 16
fi
mkdir -p $HOME/merged $HOME/gguf
python merge_lora.py $HOME/models-src/exaone-3.5-7.8b-patched $AD $HOME/merged/$NAME
python3 -c "import json,sys;p=sys.argv[1]+'/config.json';c=json.load(open(p));c['rms_norm_eps']=c['layer_norm_epsilon'];json.dump(c,open(p,'w'),indent=2)" $HOME/merged/$NAME
PYTHONPATH=$HOME/llama.cpp/gguf-py python $HOME/llama.cpp/convert_hf_to_gguf.py $HOME/merged/$NAME --outtype f16 --outfile $HOME/gguf/$NAME-f16.gguf
LD_LIBRARY_PATH=$HOME/cuda-11.8/lib64:$HOME/llama.cpp/build/bin $HOME/llama.cpp/build/bin/llama-quantize $HOME/gguf/$NAME-f16.gguf $HOME/gguf/$NAME-Q4_K_M.gguf Q4_K_M
ls -la $HOME/gguf
echo BUILD_GGUF_DONE
