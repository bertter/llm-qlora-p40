"""Open-book (right context) and wrong-context generation on the 25 held-out questions.
WITH_BASE=1 -> also run the un-tuned model; WITH_BASE=0 -> only the adapter."""
import os, json, torch
from datasets import load_dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel

MODEL = os.environ["BASE_MODEL"]; ADAPTER = os.environ["ADAPTER"]; OUTFILE = os.environ["OUTFILE"]
TRUST = os.environ.get("TRUST_REMOTE_CODE", "0") == "1"
WITH_BASE = os.environ.get("WITH_BASE", "1") == "1"
MAXLEN, N_VAL, MAXNEW = 2048, 25, int(os.environ.get("MAXNEW", "300"))
DATA = os.path.expanduser(os.environ.get("DATA", "~/data/trai_qa.jsonl"))

tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=TRUST)
if tok.pad_token is None: tok.pad_token = tok.eos_token

# same split as training: shuffle(seed 0) of the ORIGINAL file, token filter, last 25 = val
ds = load_dataset("json", data_files=os.path.expanduser("~/data/trai_qa.jsonl"), split="train").shuffle(seed=0)
def n_tokens(ex):
    msgs = ex["messages"]
    p = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    return {"n": len(tok(p, add_special_tokens=False)["input_ids"]) +
                 len(tok(msgs[-1]["content"] + tok.eos_token, add_special_tokens=False)["input_ids"])}
lens = ds.map(n_tokens)["n"]
idx = [i for i, n in enumerate(lens) if n <= MAXLEN]
val_idx = idx[-N_VAL:]
val = ds.select(val_idx)
pool = [r for j, r in enumerate(ds) if j not in set(val_idx)]       # contexts for the wrong-context test

HDR = "### 참고 지식 컨텍스트 (RAG Context):\n"; QH = "\n\n### 질문 (Question):\n"
def wrong_ctx_for(ex, k):
    cands = [r for r in pool if r["chapter"] != ex["chapter"]]
    other = cands[(k * 7919) % len(cands)]
    return other["input"]

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
base = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb, device_map={"": 0},
                                            dtype=torch.float16, trust_remote_code=TRUST)
model = PeftModel.from_pretrained(base, ADAPTER); model.eval()

def gen(messages):
    inp = tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt",
                                  return_dict=True).to("cuda:0")
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=MAXNEW, do_sample=False)
    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)

res = []
for k, ex in enumerate(val):
    msgs = ex["messages"]; sysm = [m for m in msgs if m["role"] == "system"]
    wrong = sysm + [{"role": "user", "content": HDR + wrong_ctx_for(ex, k) + QH + ex["instruction"]}]
    row = {"id": ex["id"], "question": ex["instruction"], "reference": msgs[-1]["content"],
           "wrong_context_head": wrong[-1]["content"][len(HDR):len(HDR) + 120]}
    variants = [("tuned", False)] + ([("base", True)] if WITH_BASE else [])
    for name, off in variants:
        if off:
            with model.disable_adapter():
                row[f"{name}_open"] = gen(msgs[:-1]); row[f"{name}_wrong"] = gen(wrong)
        else:
            row[f"{name}_open"] = gen(msgs[:-1]); row[f"{name}_wrong"] = gen(wrong)
    res.append(row)
    json.dump(res, open(OUTFILE, "w"), ensure_ascii=False, indent=1)
    print(f"done {k+1}/{len(val)}", flush=True)
