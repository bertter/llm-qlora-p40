"""Build refusal ("context does not contain the answer") examples from TRAINING rows only.
Writes ~/data/val_ids.json (the fixed 25 val ids, same as the first training run) and ~/data/aug_refusals.jsonl."""
import os, json, random, re
from datasets import load_dataset
from transformers import AutoTokenizer

N_AUG = int(os.environ.get("N_AUG", "100"))
MODEL = os.path.expanduser("~/models-src/exaone-3.5-7.8b-patched")
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
path = os.path.expanduser("~/data/trai_qa.jsonl")
ds = load_dataset("json", data_files=path, split="train").shuffle(seed=0)

def n_tokens(ex):
    msgs = ex["messages"]
    p = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    return {"n": len(tok(p, add_special_tokens=False)["input_ids"]) +
                 len(tok(msgs[-1]["content"] + tok.eos_token, add_special_tokens=False)["input_ids"])}
lens = ds.map(n_tokens)["n"]
idx = [i for i, n in enumerate(lens) if n <= 2048]
val_ids = [ds[i]["id"] for i in idx[-25:]]
json.dump(val_ids, open(os.path.expanduser("~/data/val_ids.json"), "w"))
print("val ids", len(val_ids), val_ids[:3])

rows = [r for r in ds if r["id"] not in set(val_ids)]
HDR = "### 참고 지식 컨텍스트 (RAG Context):\n"; QH = "\n\n### 질문 (Question):\n"
TEMPL = [
 "제공된 참고 컨텍스트({src})에는 질문하신 「{sec}」 관련 내용이 포함되어 있지 않아, 근거에 기반한 답변을 드릴 수 없습니다.\n\n"
 "• 현재 컨텍스트는 이 질문과 다른 주제를 다루고 있습니다.\n• 근거 없이 추정해서 답하면 법령·표준·수치가 부정확할 수 있으므로, 해당 주제를 다루는 문서를 다시 검색해 컨텍스트에 포함해 주시기 바랍니다.",
 "검색된 컨텍스트({src})만으로는 「{sec}」에 관한 질문에 답할 수 없습니다. 컨텍스트에서 질문과 관련된 내용을 확인할 수 없습니다.\n\n"
 "정확한 답변을 위해서는 질문 주제와 직접 관련된 문서가 필요합니다. 관련 문서를 추가로 검색해 주시면 그 근거에 맞춰 답변드리겠습니다.",
 "죄송하지만 제공된 컨텍스트({src})에는 이 질문에 대한 근거가 없습니다. 「{sec}」와 관련된 정의, 기준, 수치가 컨텍스트에 나타나지 않습니다.\n\n"
 "근거가 없는 상태에서 일반론으로 답변하면 오류 위험이 있어 답변을 보류합니다. 질문과 관련된 지식 컨텍스트를 다시 제공해 주세요.",
]
def kw(r): return {k.strip() for k in re.split(r"[,，]", r.get("keywords") or "") if k.strip()}
rng = random.Random(0)
chosen = rng.sample(rows, N_AUG)
out = []
for k, r in enumerate(chosen):
    cands = [o for o in rows if o["chapter"] != r["chapter"] and not (kw(o) & kw(r))]
    o = rng.choice(cands)
    src = (o["input"].split("\n", 1)[0]).strip()
    src = src[src.find("출처:"):].rstrip("]") if "출처:" in src else "출처 미상"
    sys_msg = [m for m in r["messages"] if m["role"] == "system"]
    ans = TEMPL[k % 3].format(src=src, sec=r["section"])
    out.append({"id": r["id"] + "-REF", "messages": sys_msg + [
        {"role": "user", "content": HDR + o["input"] + QH + r["instruction"]},
        {"role": "assistant", "content": ans}]})
with open(os.path.expanduser("~/data/aug_refusals.jsonl"), "w", encoding="utf-8") as f:
    for x in out: f.write(json.dumps(x, ensure_ascii=False) + "\n")
print("wrote", len(out), "refusal examples; sample:")
print(out[0]["messages"][1]["content"][:160].replace("\n", " "), "...")
print(out[0]["messages"][2]["content"])
