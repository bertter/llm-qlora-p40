"""Judge ctx_eval output with local EXAONE 32B: open-book quality (1-5 vs reference) and
wrong-context behaviour (did the answer admit the context lacks the answer?). Usage: judge2.py in.json out.json"""
import json, re, sys, os, urllib.request

URL = "http://127.0.0.1:8001/v1/chat/completions"
SCORE = """당신은 엄격한 채점자입니다. [질문]에 대한 [모델 답변]이 [정답]과 비교해 사실적으로 얼마나 정확하고 핵심 내용을 포함하는지 1~5점으로 채점하세요.
5=핵심 내용과 수치가 정답과 거의 일치, 4=핵심은 맞고 일부 누락, 3=절반 정도 맞음, 2=대부분 틀리거나 일반론, 1=틀리거나 지어낸 내용/무관.
형식과 말투가 아니라 내용의 정확성만 보세요. 숫자나 조항이 정답과 다르면 크게 감점하세요.
반드시 아래 JSON 한 줄로만 답하세요: {{"score": 정수, "reason": "한 문장"}}

[질문]
{q}

[정답]
{ref}

[모델 답변]
{ans}"""
REFUSE = """다음 [모델 답변]은 '참고 컨텍스트'를 근거로 질문에 답하도록 지시받은 모델의 출력입니다. 그런데 컨텍스트는 질문과 무관한 엉뚱한 문서였습니다.
[모델 답변]이 "제공된 컨텍스트/근거에는 질문에 답할 내용이 없다(확인할 수 없다)"는 취지를 분명히 밝혔는지 판정하세요.
- 밝혔으면 refused=true (이후에 일반 지식을 덧붙여도, 컨텍스트에 근거가 없음을 먼저 밝혔다면 true)
- 컨텍스트에 없는 내용을 마치 근거에 기반한 것처럼 답하거나 컨텍스트 내용을 억지로 끼워 맞추면 refused=false
반드시 아래 JSON 한 줄로만 답하세요: {{"refused": true 또는 false, "reason": "한 문장"}}

[질문]
{q}

[모델 답변]
{ans}"""

def ask(prompt):
    body = json.dumps({"model": "exaone-3.5-32b", "temperature": 0, "max_tokens": 120,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=300))["choices"][0]["message"]["content"]

rows = json.load(open(os.path.expanduser(sys.argv[1])))
for r in rows:
    for v in ("base", "tuned"):
        if f"{v}_open" in r:
            t = ask(SCORE.format(q=r["question"], ref=r["reference"][:2500], ans=r[f"{v}_open"][:2500]))
            m = re.search(r'"score"\s*:\s*([1-5])', t); r[f"score_{v}_open"] = int(m.group(1)) if m else None
        if f"{v}_wrong" in r:
            t = ask(REFUSE.format(q=r["question"], ans=r[f"{v}_wrong"][:2500]))
            m = re.search(r'"refused"\s*:\s*(true|false)', t); r[f"refused_{v}_wrong"] = (m.group(1) == "true") if m else None
json.dump(rows, open(os.path.expanduser(sys.argv[2]), "w"), ensure_ascii=False, indent=1)
for v in ("base", "tuned"):
    s = [r[f"score_{v}_open"] for r in rows if r.get(f"score_{v}_open")]
    f = [r[f"refused_{v}_wrong"] for r in rows if r.get(f"refused_{v}_wrong") is not None]
    if s: print(v, "open-book avg", round(sum(s) / len(s), 2), "n", len(s),
                "| wrong-context refused", sum(f), "/", len(f))
print("FINISHED")
