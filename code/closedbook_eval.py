"""Generate answers for the held-out val questions with base vs fine-tuned model.
closed  : question only (no context)  -> does the model know the content?
open    : original RAG prompt (context + question)
Output: JSON list written to $OUTFILE."""
import os, json, torch
from datasets import load_dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel

MODEL = os.environ["BASE_MODEL"]; ADAPTER = os.environ["ADAPTER"]; OUTFILE = os.environ["OUTFILE"]
TRUST = os.environ.get("TRUST_REMOTE_CODE", "0") == "1"
MAXLEN, N_VAL, N_OPEN = 2048, 25, int(os.environ.get("N_OPEN", "8"))
MAXNEW = int(os.environ.get("MAXNEW", "350"))
DATA = os.path.expanduser("~/data/trai_qa.jsonl")

tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=TRUST)
if tok.pad_token is None: tok.pad_token = tok.eos_token

# --- reproduce the exact validation split used in training (same seed / filter) ---
ds = load_dataset("json", data_files=DATA, split="train").shuffle(seed=0)
def n_tokens(ex):
    msgs = ex["messages"]
    p = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    return {"n": len(tok(p, add_special_tokens=False)["input_ids"]) +
                 len(tok(msgs[-1]["content"] + tok.eos_token, add_special_tokens=False)["input_ids"])}
lens = ds.map(n_tokens)["n"]
idx = [i for i, n in enumerate(lens) if n <= MAXLEN]
val = ds.select(idx[-N_VAL:])
print("val size", len(val), flush=True)

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
base = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb, device_map={"": 0},
                                            dtype=torch.float16, trust_remote_code=TRUST)
model = PeftModel.from_pretrained(base, ADAPTER); model.eval()

def gen(messages):
    inp = tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt",
                                  return_dict=True).to("cuda:0")
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=MAXNEW, do_sample=False, repetition_penalty=1.0)
    return tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)

res = []
for k, ex in enumerate(val):
    msgs = ex["messages"]; ref = msgs[-1]["content"]
    sys_msg = [m for m in msgs if m["role"] == "system"]
    closed = sys_msg + [{"role": "user", "content": ex["instruction"]}]
    row = {"id": ex["id"], "question": ex["instruction"], "reference": ref}
    for name, on in (("base", False), ("tuned", True)):
        if on:
            row[f"{name}_closed"] = gen(closed)
            if k < N_OPEN: row[f"{name}_open"] = gen(msgs[:-1])
        else:
            with model.disable_adapter():
                row[f"{name}_closed"] = gen(closed)
                if k < N_OPEN: row[f"{name}_open"] = gen(msgs[:-1])
    res.append(row)
    json.dump(res, open(OUTFILE, "w"), ensure_ascii=False, indent=1)
    print(f"done {k+1}/{len(val)}", flush=True)
