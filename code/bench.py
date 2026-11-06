"""Run public benchmarks (lm-evaluation-harness) on base vs LoRA-tuned model, 4bit, one GPU."""
import os, json, torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel
import lm_eval
from lm_eval.models.huggingface import HFLM

MODEL = os.environ["BASE_MODEL"]; ADAPTER = os.environ["ADAPTER"]; OUTFILE = os.environ["OUTFILE"]
TRUST = os.environ.get("TRUST_REMOTE_CODE", "0") == "1"
LIMIT = int(os.environ.get("LIMIT", "200"))
TASKS = os.environ.get("TASKS", "kobest_boolq,kobest_copa,kobest_hellaswag,kobest_sentineg,kobest_wic,kmmlu,mmlu").split(",")
SMALL = {"kmmlu": int(os.environ.get("LIMIT_KMMLU", "20")), "mmlu": int(os.environ.get("LIMIT_MMLU", "10"))}

tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=TRUST)
if tok.pad_token is None: tok.pad_token = tok.eos_token
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
base = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb, device_map={"": 0},
                                            dtype=torch.float16, trust_remote_code=TRUST)
model = PeftModel.from_pretrained(base, ADAPTER); model.eval()

def run(tag):
    lm = HFLM(pretrained=model, tokenizer=tok, batch_size=int(os.environ.get("BS", "4")))
    out = {}
    for t in TASKS:
        lim = SMALL.get(t, LIMIT)
        r = lm_eval.simple_evaluate(model=lm, tasks=[t], limit=lim, log_samples=False)
        out[t] = {k: v for k, v in r["results"].get(t, {}).items() if isinstance(v, (int, float))}
        # group tasks (kmmlu/mmlu) report the aggregate under the group name
        print(tag, t, {k: round(v, 4) for k, v in out[t].items() if "stderr" not in k and k != "alias"}, flush=True)
    return out

res = {}
with model.disable_adapter():
    res["base"] = run("base")
res["tuned"] = run("tuned")
json.dump(res, open(OUTFILE, "w"), ensure_ascii=False, indent=1)
print("FINISHED", flush=True)
