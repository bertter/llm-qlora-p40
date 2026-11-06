"""QLoRA on a 'messages' jsonl (system/user/assistant) for Tesla P40 (fp16). Run on one GPU."""
import os, time, torch
from datasets import load_dataset
from transformers import (AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig,
                          Trainer, TrainingArguments, DataCollatorForSeq2Seq)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

MODEL = os.environ.get("BASE_MODEL", "Qwen/Qwen2.5-3B-Instruct")
DATA = os.environ.get("DATA", os.path.expanduser("~/data/trai_qa.jsonl"))
EPOCHS = float(os.environ.get("EPOCHS", "3"))
MAXLEN = int(os.environ.get("MAXLEN", "2048"))
N_VAL = int(os.environ.get("N_VAL", "25"))
OUT = os.environ.get("OUT", os.path.expanduser("~/qlora-trai"))
TRUST = os.environ.get("TRUST_REMOTE_CODE", "0") == "1"      # EXAONE 3.5 needs its own modeling code
TARGETS = os.environ.get("TARGETS", "q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj").split(",")

tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=TRUST)
if tok.pad_token is None:
    tok.pad_token = tok.eos_token

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb,
                                             device_map={"": 0}, dtype=torch.float16,
                                             trust_remote_code=TRUST)
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
model = get_peft_model(model, LoraConfig(
    r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
    target_modules=TARGETS))
model.print_trainable_parameters()

ds = load_dataset("json", data_files=DATA, split="train")
ds = ds.shuffle(seed=0)

def encode(ex):
    msgs = ex["messages"]
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    a_ids = tok(msgs[-1]["content"] + tok.eos_token, add_special_tokens=False)["input_ids"]
    ids = p_ids + a_ids
    labels = [-100] * len(p_ids) + a_ids          # learn only the assistant answer
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": labels}

keep_msgs = ds["messages"]
ds = ds.map(encode, remove_columns=ds.column_names)
lens = sorted(len(x) for x in ds["input_ids"])
print(f"tokens min/median/p90/max: {lens[0]}/{lens[len(lens)//2]}/{lens[int(len(lens)*.9)]}/{lens[-1]}")
idx = [i for i, x in enumerate(ds["input_ids"]) if len(x) <= MAXLEN]
print(f"kept {len(idx)}/{len(ds)} examples with <= {MAXLEN} tokens")
val_msgs = [keep_msgs[i] for i in idx[-N_VAL:]]   # same rows as the unshuffled 'test' split
split = ds.select(idx).train_test_split(test_size=N_VAL, seed=0, shuffle=False)
train_ds, val_ds = split["train"], split["test"]
print(f"train={len(train_ds)} val={len(val_ds)}")

args = TrainingArguments(
    output_dir=OUT, per_device_train_batch_size=1, per_device_eval_batch_size=1,
    gradient_accumulation_steps=16, num_train_epochs=EPOCHS,
    learning_rate=2e-4, lr_scheduler_type="cosine", warmup_steps=3,
    fp16=True, logging_steps=2, eval_strategy="epoch", save_strategy="epoch", save_total_limit=2,
    optim="paged_adamw_8bit", gradient_checkpointing=True, report_to="none",
    max_grad_norm=0.3, remove_unused_columns=False)
trainer = Trainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds,
                  data_collator=DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=-100))
t0 = time.time()
trainer.train()
print(f"train_time_sec={time.time()-t0:.0f} peak_mem_gb={torch.cuda.max_memory_allocated()/1e9:.1f}")
model.save_pretrained(OUT + "/adapter")
tok.save_pretrained(OUT + "/adapter")

# sanity check on held-out question
model.eval()
m = [x for x in val_msgs if x][0]
inp = tok.apply_chat_template(m[:-1], add_generation_prompt=True, return_tensors="pt",
                              return_dict=True).to("cuda:0")
with torch.no_grad():
    out = model.generate(**inp, max_new_tokens=400, do_sample=False)
print("QUESTION:", m[-2]["content"][-300:])
print("MODEL:", tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True))
print("REFERENCE:", m[-1]["content"][:600])
