import json
import time

from core import SHADOW, HANDLE


def head(kind, target):
    return (
        f"# SHADOW OSINT — dossier\n\n"
        f"**target** `{target}`  \n"
        f"**type** {kind}  \n"
        f"**generated** {time.strftime('%Y-%m-%d %H:%M:%S')}  \n"
        f"**operator** {SHADOW} {HANDLE}\n\n---\n"
    )


def md(scan):
    out = [head(scan["kind"], scan["target"])]
    d = scan.get("data") or {}
    if d.get("llm"):
        out.append("## analyst summary\n\n" + d["llm"] + "\n")
    if d.get("pivots"):
        out.append("## next pivots\n")
        for p in d["pivots"]:
            out.append(f"- **{p.get('pivot')}** — {p.get('why')}  \n"
                       f"  confidence `{p.get('confidence')}` · {p.get('how')}")
        out.append("")
    for b in d.get("blocks", []):
        out.append(f"## {b['t']}\n")
        if b.get("note"):
            out.append(f"*{b['note']}*\n")
        rows = b.get("rows") or []
        if not rows:
            out.append("_empty_\n")
            continue
        keys = list(rows[0].keys())
        out.append("| " + " | ".join(keys) + " |")
        out.append("|" + "|".join(["---"] * len(keys)) + "|")
        for r in rows:
            out.append("| " + " | ".join(str(r.get(k, "")).replace("|", "\\|") for k in keys) + " |")
        out.append("")
    out.append(f"\n---\n\n`{SHADOW} {HANDLE}`\n")
    return "\n".join(out)


def jdump(scan):
    return json.dumps(scan, indent=2, ensure_ascii=False)


def _safe(t):
    return str(t).encode("latin-1", "replace").decode("latin-1")


def pdf_dossier(path, scan, cfg):
    from fpdf import FPDF
    import os as _os

    dark = (14, 11, 24)
    panel = (22, 18, 38)
    accent = (167, 139, 250)
    txt = (232, 230, 245)
    dim = (150, 148, 170)

    class Doc(FPDF):
        def header(self):
            self.set_fill_color(*dark)
            self.rect(0, 0, 210, 297, "F")

    pdf = Doc(orientation="P", unit="mm", format="A4")
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    unicode_ok = _os.path.exists(font_path)
    if unicode_ok:
        pdf.add_font("dv", "", font_path)
        pdf.add_font("dvb", "", bold_path if _os.path.exists(bold_path) else font_path)
        fam = "dv"
    else:
        fam = "Helvetica"

    def put(size, style="", color=txt):
        pdf.set_font(fam, style if fam == "Helvetica" else "", size)
        pdf.set_text_color(*color)

    pdf.add_page()
    pdf.set_fill_color(*panel)
    pdf.rect(15, 22, 180, 253, "F")

    put(11, "B", accent)
    pdf.set_xy(24, 34)
    pdf.cell(0, 8, "SHADOW OSINT" if not unicode_ok else "SHADOW OSINT", ln=1)

    put(26, "B", txt)
    pdf.set_x(24)
    pdf.multi_cell(160, 11, _safe(scan.get("target", ""))[:70])
    pdf.set_x(24)

    put(10, "", dim)
    pdf.set_x(24)
    pdf.cell(0, 7, "target type: " + str(scan.get("kind", "")), ln=1)
    pdf.set_x(24)
    pdf.cell(0, 7, "generated: " + time.strftime("%Y-%m-%d %H:%M"), ln=1)

    put(9, "", accent)
    pdf.set_xy(24, 240)
    pdf.cell(0, 6, "created by SHADOW VORTEX  @officiall_Blackhat", ln=1)
    pdf.set_x(24)
    put(8, "", dim)
    pdf.cell(0, 5, "shadow osint v" + str(__import__("core").VER), ln=1)

    data = scan.get("data") or {}
    llm = data.get("llm") or ""
    if llm:
        pdf.add_page()
        put(14, "B", accent)
        pdf.cell(0, 10, "EXECUTIVE SUMMARY", ln=1)
        put(9, "", txt)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(180, 5.2, _safe(llm)[:6000])

    for b in data.get("blocks", []):
        rows = b.get("rows") or []
        if not rows:
            continue
        pdf.add_page()
        put(13, "B", accent)
        pdf.cell(0, 9, _safe(str(b.get("t", "")).upper())[:60], ln=1)
        if b.get("note"):
            put(8, "", dim)
            pdf.cell(0, 6, _safe(str(b["note"]))[:80], ln=1)
        put(8, "B", accent)
        pdf.set_fill_color(*panel)
        pdf.cell(60, 7, "key", border=0, fill=True)
        pdf.cell(120, 7, "value", border=0, fill=True, ln=1)
        put(7.5, "", txt)
        for r in rows[:24]:
            line = "  ".join(f"{k}: {v}" for k, v in r.items())[:170]
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(180, 4.6, _safe(line))
    pdf.output(path)
    return path
