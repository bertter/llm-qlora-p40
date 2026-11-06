"""QLoRA on a 'messages' jsonl (system/user/assistant) for Tesla P40 (fp16). Run on one GPU."""
import os, time, torch
import json
from datasets import load_dataset, concatenate_datasets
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

VAL_IDS = set(json.load(open(os.path.expanduser("~/data/val_ids.json"))))
orig = load_dataset("json", data_files=DATA, split="train")
aug = load_dataset("json", data_files=os.path.expanduser(os.environ.get("AUG", "~/data/aug_refusals.jsonl")), split="train")
orig = orig.select_columns(["id", "messages"]); aug = aug.select_columns(["id", "messages"])
val_raw = orig.filter(lambda e: e["id"] in VAL_IDS)
train_raw = concatenate_datasets([orig.filter(lambda e: e["id"] not in VAL_IDS), aug]).shuffle(seed=0)

def encode(ex):
    msgs = ex["messages"]
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    a_ids = tok(msgs[-1]["content"] + tok.eos_token, add_special_tokens=False)["input_ids"]
    ids = p_ids + a_ids
    labels = [-100] * len(p_ids) + a_ids          # learn only the assistant answer
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": labels}

def prep(d):
    d = d.map(encode, remove_columns=d.column_names)
    return d.filter(lambda e: len(e["input_ids"]) <= MAXLEN)
train_ds, val_ds = prep(train_raw), prep(val_raw)
print(f"train={len(train_ds)} (orig+refusal) val={len(val_ds)}", flush=True)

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

