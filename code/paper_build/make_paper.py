# -*- coding: utf-8 -*-
import os, re, ast, json
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = r"C:\Users\user\Desktop\LLM-QLoRA-paper"
FIG = os.path.join(ROOT, "figures")
OUT = os.path.join(ROOT, "QLoRA_P40_논문_초안.docx")
FONT = "Malgun Gothic"; CODEFONT = "Consolas"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.5); sec.top_margin = Cm(2.5); sec.bottom_margin = Cm(2.3)

def setfont(style_or_run, name=FONT, size=None, bold=None, italic=None, color=None):
    f = style_or_run.font
    f.name = name
    rpr = style_or_run.element.get_or_add_rPr() if hasattr(style_or_run, "element") and hasattr(style_or_run.element, "get_or_add_rPr") else style_or_run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"): rf.set(qn(a), name)
    if size: f.size = Pt(size)
    if bold is not None: f.bold = bold
    if italic is not None: f.italic = italic
    if color: f.color.rgb = RGBColor.from_string(color)

st = doc.styles
setfont(st["Normal"], size=10.5)
st["Normal"].paragraph_format.line_spacing = 1.35
st["Normal"].paragraph_format.space_after = Pt(5)
for name, size, before, after in (("Heading 1", 14, 16, 6), ("Heading 2", 12, 12, 4), ("Heading 3", 10.5, 8, 3)):
    setfont(st[name], size=size, bold=True, color="111111")
    pf = st[name].paragraph_format; pf.space_before = Pt(before); pf.space_after = Pt(after); pf.keep_with_next = True

def P(text="", bold=False, italic=False, size=None, align=None, after=None, indent=True, color=None):
    p = doc.add_paragraph()
    if align == "c": p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "j" or align is None: p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent and align is None: p.paragraph_format.first_line_indent = Cm(0.5)
    if after is not None: p.paragraph_format.space_after = Pt(after)
    # **bold** inline markup
    for i, part in enumerate(re.split(r"(\*\*.+?\*\*)", text)):
        if not part: continue
        r = p.add_run(part[2:-2] if part.startswith("**") else part)
        setfont(r, size=size, bold=(bold or part.startswith("**")), italic=italic, color=color)
    return p

def H(text, lvl=1): return doc.add_heading(text, level=lvl)

def B(text, lvl=0):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(0.9 + 0.6 * lvl); p.paragraph_format.space_after = Pt(2)
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part: continue
        r = p.add_run(part[2:-2] if part.startswith("**") else part); setfont(r, bold=part.startswith("**"))
    return p

def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexcolor); tcPr.append(shd)

def CAP(text):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after = Pt(8)
    r = p.add_run(text); setfont(r, size=9, italic=False, color="333333"); return p

def T(caption, header, rows, widths, fs=8.5, align_num=True, bold_rows=()):
    cp = doc.add_paragraph(); cp.alignment = WD_ALIGN_PARAGRAPH.CENTER; cp.paragraph_format.space_after = Pt(3); cp.paragraph_format.keep_with_next = True
    r = cp.add_run(caption); setfont(r, size=9, bold=True, color="222222")
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.width = Cm(widths[i]); shade(c, "E8EDF4"); c.text = ""
        pr = c.paragraphs[0]; pr.alignment = WD_ALIGN_PARAGRAPH.CENTER; pr.paragraph_format.space_after = Pt(1)
        rr = pr.add_run(h); setfont(rr, size=fs, bold=True)
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].width = Cm(widths[i]); cells[i].text = ""
            pr = cells[i].paragraphs[0]; pr.paragraph_format.space_after = Pt(1); pr.paragraph_format.line_spacing = 1.15
            isnum = align_num and i > 0 and re.fullmatch(r"[\s\d.,+\-–%/()x±~:가-힣a-zA-Z]*", str(v)) is not None and re.search(r"\d", str(v)) is not None and len(str(v)) < 14
            pr.alignment = WD_ALIGN_PARAGRAPH.CENTER if (i > 0 and isnum) else WD_ALIGN_PARAGRAPH.LEFT
            rr = pr.add_run(str(v)); setfont(rr, size=fs, bold=(ri in bold_rows))
    for ri, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        if ri < len(t.rows) - 1 and len(t.rows) <= 12:
            for c in row.cells:
                for pr in c.paragraphs: pr.paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t

def FIGURE(fname, width_cm, caption):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(os.path.join(FIG, fname), width=Cm(width_cm))
    CAP(caption)

def CODE(text, size=7.5):
    for line in text.rstrip("\n").split("\n"):
        p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.left_indent = Cm(0.3)
        pPr = p._p.get_or_add_pPr(); shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "F3F3F1"); pPr.append(shd)
        r = p.add_run(line if line else " "); setfont(r, name=CODEFONT, size=size)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)

# footer page number
def add_page_number(section):
    p = section.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        if kind:
            fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); r._r.append(fc)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = txt; r._r.append(it)
        setfont(r, size=9)
add_page_number(sec)

# ---------- numbers computed from logs/results ----------
def parse(path):
    txt = open(path, encoding="utf-8", errors="ignore").read().replace("\r", "\n"); tr = []
    for m in re.finditer(r"\{[^{}]*'loss'[^{}]*\}", txt):
        try: d = ast.literal_eval(m.group(0))
        except Exception: continue
        if "eval_loss" in d: continue
        tr.append({k: float(v) for k, v in d.items()})
    return tr
def epoch_means(tr, n_ep):
    out = []
    for e in range(n_ep):
        v = [d["loss"] for d in tr if e <= d["epoch"] - 1e-9 < e + 1 or (e == n_ep - 1 and d["epoch"] >= n_ep - 1e-6 and d["epoch"] <= n_ep)]
        out.append(sum(v) / len(v) if v else float("nan"))
    return out
def em(tr, n):
    res = []
    for e in range(n):
        v = [d["loss"] for d in tr if e < d["epoch"] <= e + 1]
        res.append(sum(v) / len(v))
    return res
qtr = parse(os.path.join(ROOT, "logs", "qlora2.log")); etr = parse(os.path.join(ROOT, "logs", "qlora_exaone.log")); v0 = parse(os.path.join(ROOT, "logs", "qlora.log"))
qm, exm = em(qtr, 3), em(etr, 3)
v0_first = v0[0]["loss"]; v0_last = sum(d["loss"] for d in v0[-5:]) / 5
J = json.load(open(os.path.join(ROOT, "results", "judge_out.json"), encoding="utf-8"))
Bq = json.load(open(os.path.join(ROOT, "results", "bench_qwen.json"), encoding="utf-8")); Be = json.load(open(os.path.join(ROOT, "results", "bench_exaone.json"), encoding="utf-8"))
def avg(rows, k):
    v = [r[f"score_{k}"] for r in rows if r.get(f"score_{k}") is not None]; return sum(v) / len(v), len(v)
print("qwen train means", [round(x, 3) for x in qm], "exaone", [round(x, 3) for x in exm], "v0", round(v0_first, 3), round(v0_last, 3))

# ====================== TITLE ======================
P("QLoRA를 이용한 레거시 GPU(Tesla P40) 환경에서의 한국어 RAG 응답 모델 미세조정", bold=True, size=18, align="c", after=4)
P("Fine-Tuning Korean RAG Answer Models with QLoRA on Legacy GPUs (Tesla P40):\nA Comparison of Qwen2.5-3B and EXAONE 3.5 7.8B", size=11.5, align="c", after=10, color="333333")
P("[저자명] · [소속] · [연락처]", size=10, align="c", after=2, color="555555")
P("초안 · 2026년 11월 6일 (일부 실험 진행 중 — 6.7절 및 9절 참조)", size=9, align="c", after=12, color="555555")

H("요약", 1)
P("대규모 언어모델의 파라미터 효율적 미세조정은 대체로 bf16 연산과 최신 GPU를 전제로 하지만, 실제 연구실과 기관에는 Pascal 세대와 같은 레거시 장비가 남아 있는 경우가 많다. 본 연구는 bf16과 FlashAttention을 지원하지 않는 Tesla P40(24GB) 서버에서 QLoRA(4비트 NF4 양자화 + LoRA)로 한국어 RAG 질의응답 데이터(492건, AI 신뢰성·거버넌스 도서에서 구축)를 미세조정한 전 과정을 기술하고, Qwen2.5-3B-Instruct와 EXAONE 3.5 7.8B Instruct의 결과를 비교한다. 두 모델 모두 GPU 한 장에서 학습할 수 있었고(최대 GPU 메모리 각각 7.9GB, 11.8GB), 소요 시간은 각각 약 1.9시간과 4.1시간이었다. 검증 loss의 최저값은 Qwen 0.185(3에폭), EXAONE 0.196(2에폭)이었다. 근거 문단을 주지 않고 묻는 평가(검증 25문항, LLM 채점)에서는 학습 후 점수가 기본 모델보다 오히려 낮아졌고(Qwen 2.56→1.92, EXAONE 3.24→2.36), 답변 검토 결과 소규모 데이터는 지식 주입보다 응답 형식 학습으로 작용한 것으로 보인다. KoBEST, KMMLU, MMLU 표본 평가에서는 대부분의 과제에서 학습 전후 차이가 표본오차 범위 이내였으며, 기본 모델 비교에서 EXAONE 3.5 7.8B가 한국어 과제 전반에서 Qwen2.5-3B보다 높았다. 아울러 EXAONE 3.5 원격 코드와 최신 transformers 간 비호환, GGUF 변환 시 설정 키 누락 등 구현 이슈와 해결 방법을 정리하고, 모든 소스코드와 결과를 재현 가능한 형태로 정리하였다.")
P("**주제어:** QLoRA, LoRA, 한국어 LLM, RAG, 레거시 GPU, Tesla P40, EXAONE, Qwen, KMMLU, KoBEST", indent=False)
P("**Abstract.** Parameter-efficient fine-tuning usually assumes bf16 arithmetic and recent GPUs, yet many labs still operate legacy hardware. We report a complete QLoRA (4-bit NF4 + LoRA) fine-tuning pipeline on Tesla P40 (Pascal, 24 GB, no bf16/FlashAttention) for a 492-example Korean RAG question-answering set on AI trustworthiness and governance, comparing Qwen2.5-3B-Instruct and EXAONE 3.5 7.8B Instruct. Both models trained on a single GPU (peak 7.9 / 11.8 GB; 1.9 / 4.1 h). Validation loss reached 0.185 (Qwen) and 0.196 (EXAONE, epoch 2). Without supplied context, LLM-judged answer quality of the tuned models was lower than that of the base models (2.56→1.92; 3.24→2.36), suggesting that this small dataset taught answer format rather than knowledge. Differences on sampled KoBEST/KMMLU/MMLU were mostly within sampling error, and base EXAONE outperformed base Qwen on Korean tasks. We also document engineering pitfalls (remote-code incompatibility, GGUF conversion keys) and release code and results. Experiments on context-grounded evaluation and refusal-augmented retraining were still running at the time of writing.", size=9.5, indent=False)

# ====================== 1. 서론 ======================
H("1. 서론", 1)
P("LoRA[1]와 QLoRA[2]의 등장으로 수십억 파라미터 규모의 언어모델을 단일 GPU에서 미세조정하는 것이 가능해졌다. 그러나 공개된 레시피 대부분은 bf16 연산, FlashAttention, 최신 CUDA를 가정한다. 반면 기관의 유휴 서버에는 Pascal 세대(예: Tesla P40, 2016년 출시, 24GB 메모리)처럼 bf16과 텐서 코어가 없고 드라이버가 CUDA 11.x까지만 지원하는 장비가 흔하다. 이러한 환경에서 QLoRA가 실제로 동작하는지, 어떤 제약과 우회가 필요한지, 그리고 결과가 의미 있는지에 대한 구체적 보고는 드물다.")
P("본 연구의 대상 과제는 한국어 RAG(Retrieval-Augmented Generation[3]) 응답이다. 시스템 프롬프트가 \"제공된 검색 컨텍스트에 엄격히 근거하여 답하라\"고 지시하고, 사용자 입력에 근거 문단과 질문이 함께 들어가며, 모델은 구조화된 답변을 생성한다. 이 과제에서 미세조정이 무엇을 바꾸는지(지식인가, 응답 형식인가), 그리고 일반 능력을 훼손하는지를 측정하는 것이 본 연구의 목적이다.")
P("기여는 다음과 같다.")
B("**레거시 GPU 레시피:** Tesla P40에서 QLoRA를 수행하기 위한 구체적 설정(fp16 학습, 4비트 NF4, gradient checkpointing, 긴 시퀀스 처리)과 발견된 구현 이슈 및 해결책을 제시한다.")
B("**동일 조건 비교:** 같은 데이터와 같은 학습 절차에서 Qwen2.5-3B와 EXAONE 3.5 7.8B를 학습하고, 검증 loss, 근거 없는 질의 평가(LLM 채점), 공개 벤치마크(KoBEST, KMMLU, MMLU)로 비교한다.")
B("**부정적 결과의 기록:** 소규모 RAG 데이터 미세조정이 근거 없는 질의에서 기본 모델보다 낮은 점수를 보였다는 결과와 그 해석을 정직하게 보고한다.")
B("**재현성:** 학습·평가·변환 스크립트, 원시 결과, 로그, LoRA 어댑터를 정리하여 공개 가능한 패키지로 제공한다(부록 B).")

# ====================== 2. 배경 ======================
H("2. 배경 및 관련 연구", 1)
H("2.1 LoRA와 QLoRA", 2)
P("LoRA[1]는 사전학습 가중치를 고정하고 선형층 옆에 저순위 행렬 쌍(A, B)을 추가하여 이 행렬만 학습한다. QLoRA[2]는 기반 모델을 4비트 NormalFloat(NF4)로 양자화하고 이중 양자화(double quantization)와 페이지드 옵티마이저를 결합하여 메모리를 추가로 줄인다. 계산 시에는 양자화 가중치를 16비트로 복원하여 사용하며, 역전파는 LoRA 파라미터에만 흐른다.")
H("2.2 RAG와 응답 모델 미세조정", 2)
P("RAG[3]는 검색된 문서를 입력에 포함시켜 생성 모델이 외부 지식에 근거하여 답하도록 한다. RAG 응답 모델의 미세조정은 지식을 모델에 넣기보다 근거를 활용하는 방식(형식, 인용, 근거 부재 시 행동)을 학습시키는 것으로 이해되는 경우가 많다. 본 연구는 이 가정을 실험적으로 점검한다.")
H("2.3 평가 도구", 2)
P("한국어 일반 능력은 KMMLU[4](45개 분야 전문지식)와 KoBEST[5](BoolQ, COPA, HellaSwag, SentiNeg, WiC)로, 영어 일반 능력은 MMLU[6]로 측정하였다. 실행에는 lm-evaluation-harness[7]를 사용하였다. 생성 답변의 정확성은 강한 LLM이 정답과 비교하여 채점하는 LLM-as-a-judge 방식[8]을 따랐다. 모델은 Qwen2.5-3B-Instruct[10]와 EXAONE 3.5 7.8B Instruct[9]이며, 서빙을 위해 llama.cpp[11]와 GGUF 형식을 사용하였다.")

# ====================== 3. 실험 환경 ======================
H("3. 실험 환경", 1)
T("표 1. 하드웨어 및 소프트웨어 환경", ["항목", "내용"], [
    ["GPU", "Tesla P40 24GB × 2 (Pascal, sm_61, 사용 가능 약 22.9GB). GPU0은 서비스용 llama.cpp 서버가 점유, 학습·평가는 GPU1 한 장에서 수행"],
    ["드라이버 / CUDA", "NVIDIA 드라이버 470 (CUDA 11.4 지원). CUDA Toolkit 11.8을 사용자 영역에 설치(root 권한 없음)"],
    ["CPU 메모리 / OS", "251GB / Ubuntu 22.04"],
    ["Python 및 라이브러리", "Python 3.10.12, PyTorch 2.7.1+cu118, transformers 5.20.2, PEFT 0.21.2, bitsandbytes 0.50.2, datasets 5.1.0, accelerate 1.15.0, lm-evaluation-harness 0.4.13 (TRL 1.14.2는 설치만 하고 학습은 transformers Trainer 사용)"],
    ["서빙", "llama.cpp (커밋 2cbca38, 2026-11-03), CUDA 빌드(sm_61), GGUF Q4_K_M"],
], [3.6, 12.4], align_num=False)
P("P40은 bf16 연산과 FlashAttention을 지원하지 않으므로 모든 학습은 fp16 혼합정밀도로 수행하였고, 기울기 클리핑(0.3)으로 수치 불안정을 완화하였다. 4비트 양자화(bitsandbytes NF4)는 sm_61에서 정상 동작함을 확인하였다.")

# ====================== 4. 데이터 ======================
H("4. 데이터", 1)
P("데이터는 『신뢰할 수 있는 AI 시스템(Trustworthy AI Systems & Governance)』(제1~3권, 제1~8장)의 절 단위 청크에서 구축된 RAG 질의응답 492건이다. 각 사례는 시스템 프롬프트(근거에 엄격히 따를 것), 사용자 입력(### 참고 지식 컨텍스트 + 근거 문단 + ### 질문), 정답 답변으로 구성된 messages 형식이며, 장·절·질문 유형·난이도·키워드·관련 법령/표준 태그를 메타데이터로 가진다. 492건은 452개의 고유 청크에서 나왔다.")
T("표 2. 데이터셋 요약", ["항목", "값"], [
    ["총 사례 수 / 고유 청크 수", "492 / 452 (8개 장)"],
    ["질문 유형 (건수)", "개념·원칙 정의 154, 아키텍처·정량 임계값 130, 법령·표준 준수 110, 실패 사례 분석 42, 감사·캡스톤 검증 28, 실무 시나리오 28"],
    ["길이(문자) 중앙값 / p90 / 최대", "근거 906 / 1,542 / 2,822,  답변 794 / 1,420 / 3,353,  질문 144 / 233 / 415"],
    ["길이(토큰, 질문+근거+시스템+답변) 중앙값 / p90 / 최대", "Qwen 토크나이저 1,431 / 2,133 / 4,632,  EXAONE 토크나이저 1,135 / 1,707 / 3,585"],
    ["최대 길이 2,048토큰 이하 사례", "Qwen 419건, EXAONE 489건 (초과 사례는 답변 절단을 피하려고 제외)"],
    ["학습 / 검증", "Qwen 394 / 25, EXAONE 464 / 25 (셔플 시드 0, 마지막 25건을 검증으로 사용)"],
], [5.2, 10.8], align_num=False)
P("토크나이저가 다르므로 두 모델의 학습/검증 구성은 동일하지 않다(EXAONE 토크나이저가 한국어를 더 짧게 분절하여 더 많은 사례가 길이 제한 안에 들어온다). 따라서 두 모델의 검증 loss를 직접 비교할 수 없다. 같은 청크에서 나온 질문이 학습과 검증에 나뉘어 들어갔을 가능성이 있으며(청크 단위 분할을 하지 않음), 이는 검증 점수를 낙관적으로 만들 수 있다.")

# ====================== 5. 방법 ======================
H("5. 방법", 1)
H("5.1 QLoRA 설정", 2)
P("Hugging Face transformers[12]와 PEFT[13]를 사용하여 기반 모델을 NF4(이중 양자화, 계산 dtype fp16)로 GPU에 올리고 gradient checkpointing을 활성화한 뒤, 모든 선형 투영층에 LoRA를 부착하였다. 학습 대상은 답변 토큰뿐이며, 시스템·질문·근거 토큰의 레이블은 −100으로 마스킹하여 손실에서 제외하였다. 답변 끝에는 EOS 토큰을 추가하였다.")
T("표 3. 학습 하이퍼파라미터 (두 모델 공통, 대상 층 이름만 다름)", ["항목", "값"], [
    ["양자화", "NF4, double quantization, compute dtype fp16"],
    ["LoRA", "r=16, α=32, dropout=0.05"],
    ["LoRA 대상 (Qwen)", "q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj"],
    ["LoRA 대상 (EXAONE)", "q_proj, k_proj, v_proj, out_proj, c_fc_0, c_fc_1, c_proj"],
    ["최적화", "paged_adamw_8bit, 학습률 2e-4, cosine 스케줄, 워밍업 3스텝, 기울기 클리핑 0.3"],
    ["배치", "장치당 1 × 기울기 누적 16 = 유효 배치 16"],
    ["에폭 / 최대 길이", "3 / 2,048 토큰"],
    ["정밀도", "fp16 혼합정밀도, gradient checkpointing"],
    ["검증", "매 에폭 종료 시 검증 loss(답변 토큰 평균 교차엔트로피)와 체크포인트 저장"],
], [4.0, 12.0], align_num=False)
H("5.2 평가 프로토콜", 2)
B("**검증 loss:** 에폭마다 검증 25건의 답변 토큰 교차엔트로피.")
B("**근거 없는 평가(closed-book):** 검증 25문항을 근거 문단 없이 질문만 시스템 프롬프트와 함께 입력하고(탐욕적 디코딩, 최대 350 신규 토큰) 기본 모델(어댑터 비활성화)과 학습 모델의 답변을 생성한다. 채점은 로컬에서 서비스 중인 EXAONE 3.5 32B Instruct(Q4_K_M, 온도 0)가 질문·정답·답변을 보고 1~5점으로 매긴다(프롬프트는 부록 C). 근거 문단을 함께 준 경우(open-book)는 앞 8문항만 평가하였다.")
B("**공개 벤치마크:** lm-evaluation-harness를 파이썬 API로 호출(4비트 모델 + 어댑터 on/off). KoBEST 5개 과제 각 200문항, KMMLU 분야당 20문항(총 900), MMLU 분야당 10문항(총 570). few-shot은 별도 지정하지 않았고 작업 기본 설정을 따랐다. 지표는 정확도이다.")
H("5.3 서빙 파이프라인", 2)
P("학습한 어댑터를 fp16 기반 가중치에 병합(merge_and_unload)하고, llama.cpp의 변환기로 f16 GGUF를 만든 뒤 Q4_K_M으로 양자화하였다. QLoRA는 4비트 양자화 기반에서 학습되므로 fp16 기반에 병합하면 양자화 오차 불일치가 있을 수 있으며, 본 연구에서는 병합 모델의 품질을 별도로 정량 평가하지 않았다.")

# ====================== 6. 결과 ======================
H("6. 결과", 1)
H("6.1 예비 실험 (파이프라인 검증)", 2)
P(f"본 데이터 학습에 앞서 공개 한국어 지시 데이터(KoAlpaca v1.1a에서 2,000건 표본)로 Qwen2.5-3B-Instruct를 100스텝(유효 배치 16, 최대 길이 512) 학습하여 환경을 검증하였다. 소요 시간 4,382초, 최대 GPU 메모리 5.8GB였고, 학습 loss는 {v0_first:.2f}에서 마지막 5회 평균 {v0_last:.2f}로 감소하였다. 이 단계는 4비트 로딩, fp16 학습, 기울기 전파가 P40에서 정상 동작함을 확인하는 용도였으며 성능 평가는 하지 않았다.")
H("6.2 학습 결과", 2)
T("표 4. RAG 데이터 학습 결과", ["항목", "Qwen2.5-3B", "EXAONE 3.5 7.8B"], [
    ["학습 가능 파라미터", "29.9M (0.96%)", "41.9M (0.53%)"],
    ["학습 / 검증 사례", "394 / 25", "464 / 25"],
    ["총 스텝 (3에폭)", "75", "87"],
    ["소요 시간", "6,834초 (1.9시간)", "14,596초 (4.1시간)"],
    ["스텝당 시간", "약 90초", "약 168초"],
    ["최대 GPU 메모리", "7.9GB", "11.8GB"],
    ["학습 loss 에폭 평균 (1/2/3)", f"{qm[0]:.3f} / {qm[1]:.3f} / {qm[2]:.3f}", f"{exm[0]:.3f} / {exm[1]:.3f} / {exm[2]:.3f}"],
    ["검증 loss (1/2/3 에폭)", "0.2101 / 0.1864 / 0.1851", "0.2084 / 0.1960 / 0.2045"],
], [5.6, 5.2, 5.2], align_num=False)
FIGURE("fig1_loss.png", 12.5, "그림 1. 학습 loss(선)와 에폭별 검증 loss(원). 학습 loss는 로깅 간격(2스텝)의 값이다.")
P("두 모델 모두 학습 loss가 안정적으로 감소했고 발산이나 NaN은 없었다. Qwen은 검증 loss가 3에폭까지 단조 감소하였다. EXAONE은 2에폭에서 0.196으로 최저였고 3에폭에서 0.2045로 다시 올라, 학습 loss가 0.07 수준까지 내려간 것과 대비되어 3에폭째에는 약한 과적합 징후를 보였다. 검증 집합이 25건뿐이므로 이 차이(0.196 대 0.2045)는 신뢰하기 어려운 수준이며, 에폭 선택의 근거로는 약하다.")
P("EXAONE 학습 시작 시 로그에 \"모델이 입력 임베딩을 노출하지 않아 gradient checkpointing과 어댑터 사용 시 기울기가 전달되지 않을 수 있다\"는 경고가 있었다. 이 경고에도 불구하고 학습 loss가 크게 감소했으므로(1.39→0.05 수준) LoRA 파라미터에 기울기가 전달되었다고 판단하였다.")
H("6.3 근거 없는 질의 평가", 2)
n_ex = avg(J["exaone"], "base_closed")[1]
T("표 5. 근거 문단 없이 질문만 입력했을 때 LLM 채점 평균 (1–5점, 검증 25문항)", ["모델", "기본", "QLoRA 학습 후", "변화"], [
    ["Qwen2.5-3B", f"{avg(J['qwen'],'base_closed')[0]:.2f}", f"{avg(J['qwen'],'tuned_closed')[0]:.2f}", f"{avg(J['qwen'],'tuned_closed')[0]-avg(J['qwen'],'base_closed')[0]:+.2f}"],
    ["EXAONE 3.5 7.8B (2에폭 체크포인트)", f"{avg(J['exaone'],'base_closed')[0]:.2f}", f"{avg(J['exaone'],'tuned_closed')[0]:.2f}", f"{avg(J['exaone'],'tuned_closed')[0]-avg(J['exaone'],'base_closed')[0]:+.2f}"],
], [6.2, 2.6, 4.0, 3.2])
FIGURE("fig2_closedbook.png", 9.5, "그림 2. 근거 없는 평가의 LLM 채점 평균. 두 모델 모두 학습 후 점수가 낮다.")
P("두 모델 모두 학습 후 점수가 약 0.6~0.9점 낮아졌다. EXAONE의 점수 분포는 기본이 2점 2건·3점 15건·4점 8건, 학습 후가 1점 4건·2점 11건·3점 7건·4점 3건이었고, 평균 답변 길이는 764자에서 586자로 줄었다. 답변을 직접 읽어 보면 학습 모델은 데이터의 답변 형식(\"**[절 제목]**의 핵심 내용은 다음과 같이 요약됩니다\", 불릿 요약, 말미의 \"적용 법령 및 국제 표준\" 항목)을 그대로 따르면서 근거가 없는 구체 항목을 지어내는 경향이 있었고(예: 존재하지 않는 위험 ID 목록 나열), 기본 모델은 일반 지식으로 더 길고 풍부하게 답하여 더 높은 점수를 받았다. 이 결과는 394~464건의 데이터가 새 지식을 넣지 못했고 응답 형식을 학습시켰다는 해석과 부합하나, 채점자 한 종류와 25문항에 기반한 관찰이므로 가설 수준이다.")
P("근거 문단을 함께 준 경우(8문항)에서는 학습 후 점수가 Qwen 3.25→3.62, EXAONE 3.88→4.00으로 소폭 높았으나 표본이 8건이라 통계적 의미는 없다. 이 평가를 25문항으로 확대한 결과는 6.7절의 진행 중 실험에 포함된다.")
H("6.4 공개 벤치마크", 2)
rows = []
labels = [("kobest_boolq", "KoBEST BoolQ"), ("kobest_copa", "KoBEST COPA"), ("kobest_hellaswag", "KoBEST HellaSwag"), ("kobest_sentineg", "KoBEST SentiNeg"), ("kobest_wic", "KoBEST WiC")]
def a(B, v, t): return B[v][t]["acc,none"] * 100
for t, nm in labels:
    rows.append([nm, "200", f"{a(Bq,'base',t):.1f}", f"{a(Bq,'tuned',t):.1f}", f"{a(Be,'base',t):.1f}", f"{a(Be,'tuned',t):.1f}"])
kob = lambda B, v: sum(a(B, v, t) for t, _ in labels) / 5
rows.append(["KoBEST 평균", "-", f"{kob(Bq,'base'):.1f}", f"{kob(Bq,'tuned'):.1f}", f"{kob(Be,'base'):.1f}", f"{kob(Be,'tuned'):.1f}"])
rows.append(["KMMLU (45개 분야)", "900", f"{a(Bq,'base','kmmlu'):.1f}", f"{a(Bq,'tuned','kmmlu'):.1f}", f"{a(Be,'base','kmmlu'):.1f}", f"{a(Be,'tuned','kmmlu'):.1f}"])
rows.append(["MMLU (57개 분야, 영어)", "570", f"{a(Bq,'base','mmlu'):.1f}", f"{a(Bq,'tuned','mmlu'):.1f}", f"{a(Be,'base','mmlu'):.1f}", f"{a(Be,'tuned','mmlu'):.1f}"])
T("표 6. 공개 벤치마크 정확도(%) — 문항 일부 표본, 4비트 양자화 상태에서 측정", ["벤치마크", "문항 수", "Qwen 기본", "Qwen 학습", "EXAONE 기본", "EXAONE 학습"], rows, [4.4, 1.7, 2.4, 2.4, 2.7, 2.7], bold_rows=(5,))
FIGURE("fig3_bench_base.png" if os.path.exists(os.path.join(FIG, "fig3_bench_base.png")) else "fig4_bench_base.png", 12.5, "그림 3. 기본 모델의 벤치마크 정확도 비교(Qwen2.5-3B 대 EXAONE 3.5 7.8B).")
FIGURE("fig3_bench_delta.png", 12.5, "그림 4. 학습 후 정확도 변화(%p). 대부분 표본오차 범위 안이다.")
P("**모델 간 비교.** 기본 모델 기준으로 EXAONE 3.5 7.8B는 KoBEST 평균 70.7%로 Qwen2.5-3B(56.1%)보다 높았고 KMMLU도 37.1% 대 34.4%로 높았다. 영어 MMLU는 Qwen 70.2%, EXAONE 68.8%로 Qwen이 근소하게 높았다. 모델 크기(3B 대 7.8B)가 다르므로 한국어 학습 데이터의 효과와 크기 효과를 분리할 수는 없다.")
P("**학습 전후 비교.** Qwen은 KoBEST BoolQ에서 +5.5%p, SentiNeg에서 −3.5%p 변했고 KMMLU(−0.9%p)와 MMLU(0.0%p)는 거의 변하지 않았다. EXAONE은 SentiNeg −6.5%p, WiC −7.0%p, MMLU −1.8%p로 감소했고 BoolQ(+0.5), KMMLU(+0.2)는 유지되었다. 정확도의 표준오차는 과제당 200문항에서 약 3.5%p, KMMLU(900문항)에서 약 1.6%p, MMLU(570문항)에서 약 1.9%p이므로(p≈0.5~0.7 가정), 두 조건의 독립 비교 기준으로는 위 변화 중 어느 것도 통계적으로 확정할 수 없다. 문항별 로그를 저장하지 않아 대응표본 검정(McNemar 등)을 수행하지 못했다. 따라서 보수적 결론은 \"학습이 일반 능력을 크게 훼손한 증거는 없으나, 감정 분류와 단어 의미 과제에서 EXAONE이 감소하는 경향이 있어 추가 검증이 필요하다\"이다.")
H("6.5 서빙 및 효율", 2)
T("표 7. 추론 효율 (P40 한 장, llama.cpp, Q4_K_M)", ["모델", "크기", "프롬프트 처리", "생성 속도", "비고"], [
    ["EXAONE 3.5 32B Instruct", "GPU 메모리 약 20.6GB 사용", "약 231 tok/s", "약 10.6 tok/s", "서비스 중 (GPU0, 컨텍스트 8,192)"],
    ["EXAONE 3.5 7.8B + LoRA(병합)", "4.5GB (4.88 BPW)", "405 tok/s", "13.2 tok/s", "단일 질의 시험, 다른 평가 작업과 GPU 공유 중 측정"],
], [4.4, 2.6, 2.6, 2.6, 3.8], align_num=False)
P("병합·변환 파이프라인(어댑터 병합과 f16 변환 합계 2분 이내, Q4_K_M 양자화 약 70초)은 CPU만으로 수행되었다. 7.8B 병합 모델의 속도는 단일 질의를 다른 작업과 GPU를 공유한 상태에서 측정한 값이라 대표성이 낮다. 또한 이 시험에서 학습 모델이 질문(AIGA 모래시계 모델)에 답하지 않고 근거 문단의 앞부분을 옮겨 쓰는 사례가 관찰되었으며, 이는 6.7절에서 정량 평가할 예정이다.")
H("6.6 구현 이슈와 해결", 2)
T("표 8. 레거시 환경에서 겪은 문제와 해결", ["문제", "원인", "해결"], [
    ["GPU 성능 측정값이 비현실적(49 TFLOPS)", "torch.cuda.synchronize()가 현재 장치만 동기화", "synchronize(device)와 워밍업을 적용하여 장치별 약 9 TFLOPS 확인"],
    ["CUDA 12 이상 사용 불가", "드라이버 470은 CUDA 11.4까지 지원", "CUDA 11.8 Toolkit을 사용자 영역에 설치, PyTorch cu118 사용"],
    ["llama.cpp 링크 오류(cublasStrsmBatched@libcublas.so.11)", "CUDA 11.8 라이브러리 경로 미지정", "LD_LIBRARY_PATH에 cuda-11.8/lib64 지정 후 재빌드"],
    ["bf16 미지원", "Pascal 아키텍처", "fp16 학습 + 기울기 클리핑 0.3"],
    ["from_pretrained(load_in_4bit=True) 오류", "transformers 5.x가 해당 인자를 제거", "BitsAndBytesConfig로 전달. lm-eval CLI는 이 객체를 받지 못해 파이썬 API로 모델을 직접 넘김"],
    ["EXAONE 3.5 로딩/학습 실패 (create_causal_mask)", "원격 모델 코드가 input_embeds, cache_position을 사용하나 transformers 5.20은 inputs_embeds만 받음", "원본은 보존하고 복사본에서 두 줄 수정(부록 B의 exaone_modeling_compat.diff)"],
    ["EXAONE GGUF 양자화 실패 (layer_norm_rms_epsilon 없음)", "config에 layer_norm_epsilon만 있어 변환기가 RMS eps 키를 쓰지 않음", "병합본 config에 rms_norm_eps(=layer_norm_epsilon, 1e-5) 추가 후 재변환"],
    ["학습 로그에 loss가 늦게 표시", "표준출력 버퍼링", "에폭 종료 시 검증 loss로 학습 여부 확인"],
], [4.6, 5.0, 6.4], align_num=False, fs=8)
P("EXAONE 3.5 원격 코드는 실행 전에 소스(약 740줄)를 검토하여 torch와 transformers 이외의 가져오기, 네트워크 접근, exec/eval, 서브프로세스 호출이 없음을 확인하였다. 코드 신뢰 설정(trust_remote_code)은 공식 저장소(LGAI-EXAONE)에서 받은 파일에 한해 사용하였다.")
H("6.7 진행 중인 실험 (본 초안 시점 미완료)", 2)
P("다음 두 실험은 서버에서 실행 중이며 결과는 확정되지 않았다. 확정 즉시 본 절을 갱신할 예정이다.")
B("**근거 있는 평가 확대:** EXAONE 3.5 7.8B(2에폭 체크포인트)와 기본 모델을 검증 25문항 전체에서 (a) 정상 근거, (b) 다른 장의 무관한 근거를 준 경우로 평가한다. (b)에서는 \"근거에 없다\"고 답하는 비율을 LLM 판정으로 측정한다.")
B("**거절 예시 보강 재학습(v2):** 학습용 질문 100개에 무관한 근거를 붙이고 \"제공된 컨텍스트에는 해당 내용이 없다\"는 취지의 답변 3종 템플릿을 정답으로 하는 보강 데이터(학습 564건 = 원본 464건(길이 초과 3건 제외) + 보강 100건, 검증 25건은 ID로 고정, 학습-검증 누출 0건 확인)로 EXAONE을 2에폭 재학습하고 위와 같은 평가를 반복한다.")

# ====================== 7. 논의 ======================
H("7. 논의", 1)
B("**응답 형식 학습 가설:** 학습 loss와 검증 loss가 낮아지고(근거가 있는 입력에서의 답변 재현), 근거가 없는 질의에서 점수가 하락하며, 답변이 데이터 형식을 따르는 현상은 소규모 RAG 데이터의 효과가 지식 주입보다 형식 학습에 가깝다는 해석과 일치한다. 다만 근거가 있는 경우의 품질 향상은 본 연구에서 확정하지 못했다.")
B("**거절 행동의 부재:** 원본 데이터에는 \"근거에 없음\" 사례가 없어 학습 모델이 근거 부재 시 행동을 배우지 못했을 가능성이 있다. 6.7절의 보강 학습은 이 가설을 검증하는 실험이다.")
B("**레거시 GPU의 실용성:** P40 한 장에서 3B와 7.8B 모델의 QLoRA가 각각 2시간, 4시간 안에 끝났다. 실무 반복 실험에는 느리지만, 소규모 데이터에는 충분히 실용적이다. 속도 제약은 fp16, FlashAttention 부재, 4비트 역양자화 비용에서 온다.")
B("**모델 선택:** 한국어 벤치마크에서 EXAONE 3.5 7.8B가 Qwen2.5-3B를 앞섰으므로 한국어 도메인 RAG에는 EXAONE이 적합해 보이나, 파라미터 수가 2.6배 다르므로 모델 계열의 효과로 단정할 수 없다.")

# ====================== 8. 한계 ======================
H("8. 한계", 1)
B("검증과 근거 없는 평가가 25문항뿐이고, 한 번의 학습(시드 1개)이며, 반복 실험이 없다. loss 차이 0.01~0.02는 잡음 수준일 수 있다.")
B("채점자가 EXAONE 3.5 32B 한 종류이고 EXAONE 계열이어서 EXAONE 7.8B 답변에 유리한 편향이 있을 수 있다. 인간 평가나 다른 계열 채점자와의 교차 검증을 하지 못했다.")
B("공개 벤치마크는 전체 문항이 아닌 표본이고 4비트 양자화 상태에서 측정하여 공개 점수와 직접 비교할 수 없다. 대응표본 검정을 하지 못했다.")
B("같은 청크에서 나온 질문이 학습·검증에 섞였을 수 있다(청크 단위 분할 미실시).")
B("두 모델의 학습/검증 구성이 다르다(토크나이저에 따른 길이 필터). 최대 길이 2,048토큰 초과 사례(Qwen 기준 15%)는 학습에서 제외되었다.")
B("병합·GGUF 변환 후 모델의 품질을 정량 평가하지 않았다. 데이터 구축 방법(생성·검수)은 본 초안에서 서술하지 않았다.")

# ====================== 9. 결론 ======================
H("9. 결론 및 향후 연구", 1)
P("본 연구는 bf16과 FlashAttention이 없는 Tesla P40 환경에서도 QLoRA로 3B~7.8B 한국어 모델을 한 장의 GPU에서 학습할 수 있음을 보이고, 필요한 설정과 구현 이슈를 정리하였다. 492건 규모의 RAG 데이터 미세조정은 근거 없는 질의에서 기본 모델보다 낮은 점수를 보였고 일반 벤치마크는 대체로 유지되었다. 이는 소규모 데이터가 지식이 아니라 응답 형식에 영향을 준다는 해석과 부합한다. 향후에는 (1) 근거가 있는 평가의 확대와 무관 근거에 대한 거절 행동 평가, (2) 거절 예시 보강 학습의 효과 검증, (3) 청크 단위 분할과 반복 시드, (4) 대응표본 검정을 위한 문항별 로그 저장, (5) 인간 평가와 다계열 채점자 도입, (6) 병합·양자화 모델의 품질 평가를 수행할 계획이다.")

# ====================== 참고문헌 ======================
H("참고문헌", 1)
refs = [
 "Hu, E. J. et al. (2022). LoRA: Low-Rank Adaptation of Large Language Models. ICLR 2022. arXiv:2106.09685.",
 "Dettmers, T., Pagnoni, A., Holtzman, A., Zettlemoyer, L. (2023). QLoRA: Efficient Finetuning of Quantized LLMs. NeurIPS 2023. arXiv:2305.14314.",
 "Lewis, P. et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020. arXiv:2005.11401.",
 "Son, G. et al. (2024). KMMLU: Measuring Massive Multitask Language Understanding in Korean. arXiv:2402.11548.",
 "Jang, M. et al. (2022). KoBEST: Korean Balanced Evaluation of Significant Tasks. COLING 2022. arXiv:2204.04541.",
 "Hendrycks, D. et al. (2021). Measuring Massive Multitask Language Understanding. ICLR 2021. arXiv:2009.03300.",
 "Gao, L. et al. A framework for few-shot language model evaluation (lm-evaluation-harness). Zenodo / GitHub: EleutherAI/lm-evaluation-harness.",
 "Zheng, L. et al. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023 Datasets and Benchmarks. arXiv:2306.05685.",
 "LG AI Research (2024). EXAONE 3.5: Series of Large Language Models for Real-world Use Cases. arXiv:2412.04862.",
 "Qwen Team (2024). Qwen2.5 Technical Report. arXiv:2412.15115.",
 "Gerganov, G. et al. llama.cpp. GitHub: ggml-org/llama.cpp.",
 "Wolf, T. et al. (2020). Transformers: State-of-the-Art Natural Language Processing. EMNLP 2020 System Demonstrations.",
 "Mangrulkar, S. et al. (2022). PEFT: State-of-the-art Parameter-Efficient Fine-Tuning methods. GitHub: huggingface/peft.",
]
for i, r in enumerate(refs, 1):
    p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(0.9); p.paragraph_format.first_line_indent = Cm(-0.9); p.paragraph_format.space_after = Pt(2)
    rr = p.add_run(f"[{i}] {r}"); setfont(rr, size=9)
P("※ 서지 정보(저자 목록, 게재 정보)는 투고 전에 원문으로 한 번 더 확인할 것.", size=9, italic=True, indent=False)

# ====================== 부록 ======================
doc.add_page_break()
H("부록 A. 학습 곡선 외 추가 결과", 1)
T("표 A1. 근거 없는 평가의 모델별 점수 분포 (EXAONE 3.5 7.8B)", ["점수", "1", "2", "3", "4", "5"], [
    ["기본", "0", "2", "15", "8", "0"], ["학습 후", "4", "11", "7", "3", "0"]], [3.0, 2.4, 2.4, 2.4, 2.4, 2.4])
T("표 A2. 정상 근거(open-book) 8문항 평균 점수", ["모델", "기본", "학습 후"], [
    ["Qwen2.5-3B", f"{avg([r for r in J['qwen'] if 'score_base_open' in r],'base_open')[0]:.2f}", f"{avg([r for r in J['qwen'] if 'score_tuned_open' in r],'tuned_open')[0]:.2f}"],
    ["EXAONE 3.5 7.8B", f"{avg([r for r in J['exaone'] if 'score_base_open' in r],'base_open')[0]:.2f}", f"{avg([r for r in J['exaone'] if 'score_tuned_open' in r],'tuned_open')[0]:.2f}"]], [6.0, 3.0, 3.0])

H("부록 B. 소스코드·결과 자료 위치와 재현 방법", 1)
P("모든 자료는 아래 폴더 한 곳에 모아 두었다(총 약 440MB, 어댑터 포함).", indent=False)
T("표 B1. 자료 구성", ["경로 (LLM-QLoRA-paper/)", "내용"], [
    ["code/qlora_train.py", "예비 실험(KoAlpaca) 학습"],
    ["code/qlora_train2.py", "RAG 데이터 QLoRA 학습 (Qwen, messages 형식, 검증 분할)"],
    ["code/qlora_train3.py", "train2의 모델 비의존 버전(환경변수: BASE_MODEL, TARGETS, TRUST_REMOTE_CODE) — EXAONE 학습에 사용"],
    ["code/qlora_train4.py", "거절 예시 보강 데이터 + 고정 검증 ID를 쓰는 재학습 스크립트(v2, 진행 중)"],
    ["code/closedbook_eval.py, judge.py", "근거 없는 평가 답변 생성 / LLM 채점"],
    ["code/ctx_eval.py, judge2.py", "근거 있는 평가(정상·무관 근거) 생성 / 채점 (진행 중)"],
    ["code/bench.py", "lm-evaluation-harness 파이썬 실행기 (어댑터 on/off)"],
    ["code/make_aug.py", "거절 예시 100건 생성과 검증 ID 고정"],
    ["code/merge_lora.py, build_gguf.sh", "어댑터 병합 → f16 GGUF → Q4_K_M 변환"],
    ["code/exaone_modeling_compat.diff", "EXAONE 3.5 원격 코드의 호환 수정(2줄)"],
    ["code/run_*.sh", "작업 연결(체인) 스크립트"],
    ["results/cb_*.json, judge_out.json", "근거 없는 평가 원시 답변과 채점 결과"],
    ["results/bench_qwen.json, bench_exaone.json", "공개 벤치마크 결과(기본/학습 후)"],
    ["logs/", "학습·평가·변환 로그"],
    ["adapters/", "LoRA 어댑터: Qwen2.5-3B, EXAONE 3.5 7.8B(2에폭 체크포인트, 3에폭 최종)"],
    ["derived_data/", "고정 검증 ID와 거절 보강 데이터(원본 도서 내용 일부 포함)"],
    ["figures/", "논문 그림 4종(PNG)"],
], [6.6, 9.4], align_num=False, fs=8)
P("**PC:** C:\\Users\\user\\Desktop\\LLM-QLoRA-paper\\ (동일 내용의 압축 파일: C:\\Users\\user\\Desktop\\LLM-QLoRA-paper.zip)", indent=False)
P("**서버(원본):** /home/ubuntu/paper_package/ (코드와 결과의 원본은 홈 디렉터리: ~/*.py, ~/*.json, ~/*.log)", indent=False)
P("**원본 데이터(미포함):** 학습 데이터셋 원본(AI_신뢰성_RAG_QA_학습데이터셋.jsonl 등 4개 파일)은 저자 PC의 별도 폴더에 있으며 패키지에는 포함하지 않았다. derived_data/에는 학습 데이터에서 파생된 일부 내용이 들어 있으므로 외부 공개 전에 저작권과 공개 범위를 확인해야 한다.", indent=False)
P("**재현 순서(요약):**", indent=False)
CODE("""# 1) 환경: CUDA 11.8 toolkit(사용자 영역), PyTorch 2.7.1+cu118, 위 표 1의 라이브러리
# 2) 학습 (Qwen)
CUDA_VISIBLE_DEVICES=1 python qlora_train2.py
# 3) 학습 (EXAONE; 호환 수정본 폴더와 대상 층 지정)
BASE_MODEL=<patched-exaone-dir> TRUST_REMOTE_CODE=1 \\
TARGETS=q_proj,k_proj,v_proj,out_proj,c_fc_0,c_fc_1,c_proj \\
OUT=./qlora-trai-exaone python qlora_train3.py
# 4) 평가
python closedbook_eval.py ; python judge.py ; python bench.py
# 5) 서빙용 변환
./build_gguf.sh <adapter_dir> <name>""")

H("부록 C. LLM 채점 프롬프트", 1)
CODE("""[채점 프롬프트 요지 — code/judge.py 의 PROMPT]
당신은 엄격한 채점자입니다. [질문]에 대한 [모델 답변]이 [정답]과 비교해 사실적으로 얼마나
정확하고 핵심 내용을 포함하는지 1~5점으로 채점하세요.
5=핵심 내용과 수치가 정답과 거의 일치, 4=핵심은 맞고 일부 누락, 3=절반 정도 맞음,
2=대부분 틀리거나 일반론, 1=틀리거나 지어낸 내용/무관.
형식과 말투가 아니라 내용의 정확성만 보세요. 숫자나 조항이 정답과 다르면 크게 감점하세요.
반드시 JSON 한 줄로만 답하세요: {"score": 정수, "reason": "한 문장"}
(채점 모델: EXAONE 3.5 32B Instruct Q4_K_M, temperature=0, max_tokens=120)""", size=8)

H("부록 D. 핵심 소스코드", 1)
P("D.1 학습 스크립트 (qlora_train3.py, 전체)", bold=True, indent=False)
CODE(open(os.path.join(ROOT, "code", "qlora_train3.py"), encoding="utf-8").read(), size=7)
P("D.2 거절 예시 보강 데이터 생성 (make_aug.py, 핵심부)", bold=True, indent=False)
src = open(os.path.join(ROOT, "code", "make_aug.py"), encoding="utf-8").read()
i0 = src.index("TEMPL = ["); CODE(src[i0:], size=7)
P("D.3 어댑터 병합 (merge_lora.py, 전체)", bold=True, indent=False)
CODE(open(os.path.join(ROOT, "code", "merge_lora.py"), encoding="utf-8").read(), size=7)
P("D.4 EXAONE 원격 코드 호환 수정 (exaone_modeling_compat.diff)", bold=True, indent=False)
CODE(open(os.path.join(ROOT, "code", "exaone_modeling_compat.diff"), encoding="utf-8").read(), size=7)

doc.save(OUT); print("saved", OUT)
