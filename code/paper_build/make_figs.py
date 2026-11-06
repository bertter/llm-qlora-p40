import re, json, os, ast
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import rcParams

ROOT = r"C:\Users\user\Desktop\LLM-QLoRA-paper"
FIG = os.path.join(ROOT, "figures"); os.makedirs(FIG, exist_ok=True)
rcParams["font.family"] = "Malgun Gothic"; rcParams["axes.unicode_minus"] = False
BLUE, ORANGE = "#2a78d6", "#eb6834"; INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"

def style(ax):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for s in ("left", "bottom"): ax.spines[s].set_color("#9c9b96")
    ax.tick_params(colors=MUTED, labelsize=9); ax.yaxis.grid(True, color=GRID, lw=0.8); ax.set_axisbelow(True)

def parse(path):
    txt = open(path, encoding="utf-8", errors="ignore").read().replace("\r", "\n")
    tr, ev = [], []
    for m in re.finditer(r"\{[^{}]*'(?:loss|eval_loss)'[^{}]*\}", txt):
        try: d = ast.literal_eval(m.group(0))
        except Exception: continue
        d = {k: float(v) for k, v in d.items()}
        (ev if "eval_loss" in d else tr).append(d)
    return tr, ev

q_tr, q_ev = parse(os.path.join(ROOT, "logs", "qlora2.log"))
e_tr, e_ev = parse(os.path.join(ROOT, "logs", "qlora_exaone.log"))
print("qwen train/eval points", len(q_tr), len(q_ev), "| exaone", len(e_tr), len(e_ev))
print("qwen eval", [(d["epoch"], d["eval_loss"]) for d in q_ev]); print("exaone eval", [(d["epoch"], d["eval_loss"]) for d in e_ev])

# Fig 1: training loss vs epoch (+ markers for validation loss)
fig, ax = plt.subplots(figsize=(6.4, 3.4), dpi=200)
ax.plot([d["epoch"] for d in q_tr], [d["loss"] for d in q_tr], color=BLUE, lw=1.6, label="Qwen2.5-3B 학습 loss")
ax.plot([d["epoch"] for d in e_tr], [d["loss"] for d in e_tr], color=ORANGE, lw=1.6, label="EXAONE 3.5 7.8B 학습 loss")
ax.plot([d["epoch"] for d in q_ev], [d["eval_loss"] for d in q_ev], "o", color=BLUE, mfc="white", mew=1.8, ms=7, label="Qwen 검증 loss")
ax.plot([d["epoch"] for d in e_ev], [d["eval_loss"] for d in e_ev], "o", color=ORANGE, mfc="white", mew=1.8, ms=7, label="EXAONE 검증 loss")
ax.set_xlabel("에폭", color=MUTED); ax.set_ylabel("loss", color=MUTED); ax.set_xticks([0, 1, 2, 3]); style(ax)
ax.legend(frameon=False, fontsize=8, labelcolor=INK)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig1_loss.png")); plt.close(fig)

# Fig 2: closed-book LLM-judge score
J = json.load(open(os.path.join(ROOT, "results", "judge_out.json"), encoding="utf-8"))
def avg(rows, k):
    v = [r[f"score_{k}"] for r in rows if r.get(f"score_{k}") is not None]; return sum(v) / len(v)
vals = {m: (avg(J[m], "base_closed"), avg(J[m], "tuned_closed")) for m in ("qwen", "exaone")}
print("closed-book", vals)
fig, ax = plt.subplots(figsize=(5.4, 3.4), dpi=200)
x = [0, 1]; w = 0.34
for i, (m, lab) in enumerate((("qwen", "Qwen2.5-3B"), ("exaone", "EXAONE 3.5 7.8B"))):
    b, t = vals[m]
    ax.bar(i - w / 2 - 0.01, b, w, color=BLUE, label="기본 모델" if i == 0 else None)
    ax.bar(i + w / 2 + 0.01, t, w, color=ORANGE, label="QLoRA 학습 후" if i == 0 else None)
    ax.text(i - w / 2 - 0.01, b + 0.05, f"{b:.2f}", ha="center", fontsize=9, color=INK)
    ax.text(i + w / 2 + 0.01, t + 0.05, f"{t:.2f}", ha="center", fontsize=9, color=INK)
ax.set_xticks(x); ax.set_xticklabels(["Qwen2.5-3B", "EXAONE 3.5 7.8B"], color=INK); ax.set_ylim(0, 5)
ax.set_ylabel("LLM 채점 평균 (1–5점)", color=MUTED); style(ax); ax.legend(frameon=False, fontsize=8, labelcolor=INK, loc="upper left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig2_closedbook.png")); plt.close(fig)

# Fig 3: benchmark deltas (tuned - base), percentage points
Bq = json.load(open(os.path.join(ROOT, "results", "bench_qwen.json"), encoding="utf-8"))
Be = json.load(open(os.path.join(ROOT, "results", "bench_exaone.json"), encoding="utf-8"))
tasks = ["kobest_boolq", "kobest_copa", "kobest_hellaswag", "kobest_sentineg", "kobest_wic", "kmmlu", "mmlu"]
names = ["BoolQ", "COPA", "HellaSwag", "SentiNeg", "WiC", "KMMLU", "MMLU"]
def d(B, t): return (B["tuned"][t]["acc,none"] - B["base"][t]["acc,none"]) * 100
dq = [d(Bq, t) for t in tasks]; de = [d(Be, t) for t in tasks]
print("delta qwen", [round(v, 1) for v in dq]); print("delta exaone", [round(v, 1) for v in de])
fig, ax = plt.subplots(figsize=(6.6, 3.5), dpi=200)
xs = list(range(len(tasks))); w = 0.36
ax.bar([i - w / 2 - 0.01 for i in xs], dq, w, color=BLUE, label="Qwen2.5-3B")
ax.bar([i + w / 2 + 0.01 for i in xs], de, w, color=ORANGE, label="EXAONE 3.5 7.8B")
for i in xs:
    for off, v in ((-w / 2 - 0.01, dq[i]), (w / 2 + 0.01, de[i])):
        ax.text(i + off, v + (0.3 if v >= 0 else -0.9), f"{v:+.1f}", ha="center", fontsize=7.5, color=INK)
ax.axhline(0, color="#9c9b96", lw=1); ax.set_ylim(-9.5, 7.5); ax.set_xticks(xs); ax.set_xticklabels(names, color=INK, fontsize=9)
ax.tick_params(axis="x", pad=8)
ax.set_ylabel("정확도 변화 (%p, 학습 후 - 기본)", color=MUTED); style(ax)
ax.legend(frameon=False, fontsize=8, labelcolor=INK, loc="lower left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig3_bench_delta.png")); plt.close(fig)

# Fig 4: base-model accuracy comparison (Qwen vs EXAONE)
fig, ax = plt.subplots(figsize=(6.6, 3.5), dpi=200)
bq = [Bq["base"][t]["acc,none"] * 100 for t in tasks]; be = [Be["base"][t]["acc,none"] * 100 for t in tasks]
ax.bar([i - w / 2 - 0.01 for i in xs], bq, w, color=BLUE, label="Qwen2.5-3B (기본)")
ax.bar([i + w / 2 + 0.01 for i in xs], be, w, color=ORANGE, label="EXAONE 3.5 7.8B (기본)")
for i in xs:
    ax.text(i - w / 2 - 0.01, bq[i] + 1, f"{bq[i]:.0f}", ha="center", fontsize=7.5, color=INK)
    ax.text(i + w / 2 + 0.01, be[i] + 1, f"{be[i]:.0f}", ha="center", fontsize=7.5, color=INK)
ax.set_xticks(xs); ax.set_xticklabels(names, color=INK, fontsize=9); ax.set_ylim(0, 100)
ax.set_ylabel("정확도 (%)", color=MUTED); style(ax); ax.legend(frameon=False, fontsize=8, labelcolor=INK, loc="upper right", ncol=1)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig4_bench_base.png")); plt.close(fig)
print("figures written")
