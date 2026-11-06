"""Score generated answers 1-5 against the reference with the local EXAONE 32B (llama-server :8001)."""
import json, re, sys, urllib.request, os

URL = "http://127.0.0.1:8001/v1/chat/completions"
PROMPT = """당신은 엄격한 채점자입니다. [질문]에 대한 [모델 답변]이 [정답]과 비교해 사실적으로 얼마나 정확하고 핵심 내용을 포함하는지 1~5점으로 채점하세요.
5=핵심 내용과 수치가 정답과 거의 일치, 4=핵심은 맞고 일부 누락, 3=절반 정도 맞음, 2=대부분 틀리거나 일반론, 1=틀리거나 지어낸 내용/무관.
형식과 말투가 아니라 내용의 정확성만 보세요. 숫자나 조항이 정답과 다르면 크게 감점하세요.
반드시 아래 JSON 한 줄로만 답하세요: {{"score": 정수, "reason": "한 문장"}}

[질문]
{q}

[정답]
{ref}

[모델 답변]
{ans}"""

def judge(q, ref, ans):
    body = json.dumps({"model": "exaone-3.5-32b", "temperature": 0, "max_tokens": 120,
                       "messages": [{"role": "user", "content": PROMPT.format(q=q, ref=ref[:2500], ans=ans[:2500])}]}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    txt = json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]["content"]
    m = re.search(r'"score"\s*:\s*([1-5])', txt)
    return (int(m.group(1)) if m else None), txt.strip()

out = {}
for name in ("qwen", "exaone"):
    rows = json.load(open(os.path.expanduser(f"~/cb_{name}.json")))
    for r in rows:
        for key in ("base_closed", "tuned_closed", "base_open", "tuned_open"):
            if key in r:
                s, why = judge(r["question"], r["reference"], r[key])
                r[f"score_{key}"] = s; r[f"why_{key}"] = why
    out[name] = rows
    json.dump(out, open(os.path.expanduser("~/judge_out.json"), "w"), ensure_ascii=False, indent=1)
    print("judged", name, len(rows), flush=True)

def avg(rows, k):
    v = [r[f"score_{k}"] for r in rows if r.get(f"score_{k}") is not None]
    return (round(sum(v) / len(v), 2), len(v)) if v else None
for name, rows in out.items():
    print(name, {k: avg(rows, k) for k in ("base_closed", "tuned_closed", "base_open", "tuned_open")})
print("FINISHED", flush=True)
