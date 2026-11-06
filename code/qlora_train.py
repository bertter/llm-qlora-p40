"""QLoRA fine-tuning demo for Tesla P40 (no bf16 -> fp16). Run on GPU1 only."""
import os, sys, time, json, torch
from datasets import load_dataset
from transformers import (AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig,
                          Trainer, TrainingArguments, DataCollatorForSeq2Seq)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

MODEL = os.environ.get("BASE_MODEL", "Qwen/Qwen2.5-3B-Instruct")
DATA = os.environ.get("DATA", "beomi/KoAlpaca-v1.1a")      # or a local .jsonl with instruction/output
N = int(os.environ.get("N_SAMPLES", "2000"))
STEPS = int(os.environ.get("MAX_STEPS", "100"))
MAXLEN = int(os.environ.get("MAXLEN", "512"))
OUT = os.environ.get("OUT", os.path.expanduser("~/qlora-out"))

tok = AutoTokenizer.from_pretrained(MODEL)
if tok.pad_token is None:
    tok.pad_token = tok.eos_token

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb,
                                             device_map={"": 0}, dtype=torch.float16)
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
model = get_peft_model(model, LoraConfig(
    r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
model.print_trainable_parameters()

if DATA.endswith(".jsonl"):
    ds = load_dataset("json", data_files=DATA, split="train")
else:
    ds = load_dataset(DATA, split="train")
ds = ds.shuffle(seed=0).select(range(min(N, len(ds))))
cols = ds.column_names
q_col = "instruction" if "instruction" in cols else cols[0]
a_col = "output" if "output" in cols else cols[1]

def encode(ex):
    msgs = [{"role": "user", "content": ex[q_col]}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    a_ids = tok(ex[a_col] + tok.eos_token, add_special_tokens=False)["input_ids"]
    ids = (p_ids + a_ids)[:MAXLEN]
    labels = ([-100] * len(p_ids) + a_ids)[:MAXLEN]      # learn only the answer
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": labels}

ds = ds.map(encode, remove_columns=cols)

args = TrainingArguments(
    output_dir=OUT, per_device_train_batch_size=2, gradient_accumulation_steps=8,
    max_steps=STEPS, learning_rate=2e-4, lr_scheduler_type="cosine", warmup_steps=5,
    fp16=True, logging_steps=5, save_steps=STEPS, save_total_limit=1,
    optim="paged_adamw_8bit", gradient_checkpointing=True, report_to="none",
    max_grad_norm=0.3, remove_unused_columns=False)
trainer = Trainer(model=model, args=args, train_dataset=ds,
                  data_collator=DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=-100))
t0 = time.time()
trainer.train()
print(f"train_time_sec={time.time()-t0:.0f} peak_mem_gb={torch.cuda.max_memory_allocated()/1e9:.1f}")
model.save_pretrained(OUT + "/adapter")
tok.save_pretrained(OUT + "/adapter")

# quick before/after sanity sample with the adapter
model.eval()
q = "한국의 수도는 어디이고, 그곳의 대표적인 관광지를 세 곳 알려줘."
inp = tok.apply_chat_template([{"role": "user", "content": q}], add_generation_prompt=True,
                              return_tensors="pt", return_dict=True).to("cuda:0")
with torch.no_grad():
    out = model.generate(**inp, max_new_tokens=150, do_sample=False)
print("SAMPLE:", tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True))
