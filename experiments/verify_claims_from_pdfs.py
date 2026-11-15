"""
逐条核验正文中"归因于文献"的高风险数值断言。
方法：从本地 PDF 抽取文本，检索目标数字/短语，截取上下文供人工判断。
"""
import os, re, glob, sys

try:
    from pypdf import PdfReader
except ImportError:
    print("need pypdf"); sys.exit(1)

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\paper-references"


def find_pdf(*pats):
    for f in os.listdir(D):
        if not f.lower().endswith('.pdf'):
            continue
        for p in pats:
            if re.search(p, f, re.I):
                return os.path.join(D, f)
    return None


def text_of(path, maxpages=None):
    r = PdfReader(path)
    n = len(r.pages)
    pages = range(n) if maxpages is None else range(min(n, maxpages))
    out = []
    for i in pages:
        try:
            t = r.pages[i].extract_text() or ""
        except Exception:
            t = ""
        out.append(t)
    return re.sub(r"\s+", " ", " ".join(out))


def hunt(label, path, patterns, window=200, maxhits=3):
    print("=" * 100)
    print(f"[{label}]")
    if not path:
        print("  ❌ 本地未找到对应 PDF\n")
        return
    print(f"  文件: {os.path.basename(path)}")
    try:
        t = text_of(path)
    except Exception as e:
        print(f"  ❌ 抽取失败: {e}\n")
        return
    print(f"  文本长度: {len(t):,} 字符")
    for pat in patterns:
        hits = list(re.finditer(pat, t, re.I))
        if not hits:
            print(f"  ✗ 未找到 /{pat}/")
        else:
            print(f"  ✓ /{pat}/  命中 {len(hits)} 次；首处上下文：")
            for m in hits[:maxhits]:
                s = max(0, m.start() - window // 2)
                ctx = t[s:m.end() + window]
                print(f"      …{ctx}…")
    print()


# ── 1. Kurtz 2007：2030 年 3.48 million
hunt("Kurtz 2007 — '3.4 million by 2030'",
     find_pdf(r"Projections of Primary"),
     [r"3\.48\s*million", r"3,?480,?000", r"by 2030", r"572,?000|478,?000"])

# ── 2. Chen 2020：KOA 患病率 14.6%
hunt("Chen 2020 — 'symptomatic knee OA ~14.6%'",
     find_pdf(r"Prevalence of Symptomatic Knee Osteoarthritis"),
     [r"14\.6\s*%", r"14\.6", r"pooled prevalence"])

# ── 3. Bade 2010：1 月 44%、3 月 80%、6 月仍低 43%
hunt("Bade 2010 — '44% at 1 mo / 80% at 3 mo / 43% deficit at 6 mo'",
     find_pdf(r"Outcomes Before and After Total Knee"),
     [r"44\s*%", r"\b80\s*%", r"43\s*%", r"quadriceps", r"55\.9|20\s*%"])

# ── 4. Loeza 2023：非运动员 H/Q ≈ 0.50–0.53
hunt("Loeza 2023 — 'H/Q 0.50-0.53 in non-athletes'",
     find_pdf(r"Hamstringsquadriceps|looking in wrong"),
     [r"0\.5[0-3]", r"0,5[0-3]", r"non-?athlete", r"60\s*[°º]/?s"])

# ── 5. Patoz 2021：COM 法 RMSE ≤ 6.5% / 0.17 BW
hunt("Patoz 2021 — 'Newtonian COM <=6.5% BW'",
     find_pdf(r"sacral marker"),
     [r"6\.5\s*%", r"0\.17", r"RMSE", r"bias"])

# ── 6. Stenum 2021：无标记 3–5° 噪声
hunt("Stenum 2021 — 'markerless 3-5 deg error'",
     find_pdf(r"Stenum"),
     [r"3\.8\s*[°º]?", r"4\.[0-9]\s*[°º]", r"RMSE", r"mean absolute error", r"degrees"])

# ── 7. Koo & Li 2016：ICC 阈值
hunt("Koo 2016 — ICC thresholds (>0.90 excellent etc.)",
     find_pdf(r"Koo"),
     [r"0\.90", r"excellent", r"0\.75", r"poor"])

# ── 8. Grindem 2016：LSI >= 90%
hunt("Grindem 2016 — 'LSI >= 90%'",
     find_pdf(r"Simple decision rules"),
     [r"90\s*%", r"limb symmetry", r"LSI", r"84\s*%"])

# ── 9. Winter：步行 20–50% 最大肌力
hunt("Winter — 'walking requires 20-50% of max strength'",
     find_pdf(r"balance and posture|Winter"),
     [r"20\s*[-–]\s*50", r"% of maximum", r"maximal voluntary"])
