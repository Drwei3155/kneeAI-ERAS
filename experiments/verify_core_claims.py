"""核验论文的核心科学论断：无 EMG 的 Hill 模型"幅度缩放受限/低估峰值"的文献依据。"""
import os, re
from pypdf import PdfReader

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\paper-references"


def pick(pat):
    for f in os.listdir(D):
        if f.lower().endswith('.pdf') and re.search(pat, f, re.I):
            return os.path.join(D, f)
    return None


def txt(p):
    r = PdfReader(p)
    return re.sub(r"\s+", " ", " ".join((pg.extract_text() or "") for pg in r.pages))


def hunt(label, path, pats, w=260):
    print("=" * 96)
    print(f"[{label}]")
    if not path:
        print("  本地无\n"); return
    print(f"  {os.path.basename(path)[:88]}")
    try:
        t = txt(path)
    except Exception as e:
        print(f"  抽取失败 {e}\n"); return
    for pat in pats:
        hits = list(re.finditer(pat, t, re.I))
        if not hits:
            print(f"  ✗ /{pat}/")
        else:
            print(f"  ✓ /{pat}/ x{len(hits)}")
            for m in hits[:2]:
                s = max(0, m.start() - w // 3)
                print(f"      …{t[s:m.end()+w]}…")
    print()


# 1. Lloyd & Besier 2003：论文称"无 EMG 时 RMSE 30-50 N·m"
hunt("Lloyd & Besier 2003 — 'no-EMG RMSE 30-50 N·m / r 值'",
     pick(r"EMG-driven musculoskeletal model"),
     [r"30\s*[-–]\s*50", r"r\s*=\s*0\.[0-9]+", r"without EMG|no EMG|EMG-?free",
      r"root mean square|RMSE"])

# 2. Sartori 2012：论文称"无 EMG 时 r < 0.50，有 EMG 时 r > 0.85"
hunt("Sartori 2012 — 'EMG-free r<0.50 vs EMG-driven r>0.85'",
     pick(r"Forward-Dynamic|forward-dynamic"),
     [r"r\s*>\s*0\.8", r"0\.85", r"r\s*<\s*0\.5", r"0\.50", r"coefficient of determination|R2|R²"])

# 3. Buchanan 2004：论文引它支持"数据驱动模型增强"
hunt("Buchanan 2004 — 是否报告无EMG时的精度",
     pick(r"Neuromusculoskeletal Modeling"),
     [r"EMG", r"accurate|accuracy", r"moment"])

# 4. Wesseling 2015（论文正文是否引用？）
hunt("Wesseling 2015 — 通用模型在病理步态的系统偏差",
     pick(r"Wesseling|Derikx|knee osteoarthritis"),
     [r"generic", r"systematic", r"bias"])
