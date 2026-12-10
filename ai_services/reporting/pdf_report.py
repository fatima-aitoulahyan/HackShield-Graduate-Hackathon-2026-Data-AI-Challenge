"""Rapport PDF (ReportLab)."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .explain import decision_label, default_lang

COLORS = {"COVERED": "#1b7f3b", "NOT_COVERED": "#b3261e", "HUMAN_REVIEW": "#b26a00"}
TITLES = {
    "fr": dict(report="Rapport d'analyse de sinistre", decision="Décision", why="Justification", docs="Documents",
               damage="Dégâts détectés", policy="Analyse du contrat", fraud="Contrôle d'incohérences",
               none="Aucun", note="Rapport généré automatiquement : toute décision défavorable doit être confirmée par un humain."),
    "en": dict(report="Claim analysis report", decision="Decision", why="Justification", docs="Documents",
               damage="Detected damage", policy="Policy analysis", fraud="Inconsistency check",
               none="None", note="Automatically generated report: any adverse decision must be confirmed by a human."),
}


def _esc(text) -> str:
    return str(text if text is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_pdf(result: dict, output_path, lang: str | None = None) -> str:
    lang = lang or default_lang()
    t = TITLES[lang]
    styles = getSampleStyleSheet()
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], spaceBefore=10)
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8, textColor=colors.grey)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.8 * cm, title=f"{t['report']} {result.get('claim_id', '')}")
    story = [Paragraph(f"{t['report']} – {_esc(result.get('claim_id'))}", styles["Title"])]

    decision = result.get("decision", "HUMAN_REVIEW")
    label = Paragraph(f"<font color='{COLORS.get(decision, '#000000')}' size=16><b>{t['decision']} : "
                      f"{_esc(decision_label(decision, lang))}</b></font>", styles["Normal"])
    story += [label, Spacer(1, 6), Paragraph(t["why"], h2)]
    for line in result.get("explanation", []):
        story.append(Paragraph(f"• {_esc(line)}", styles["Normal"]))

    docs = (result.get("document_analysis") or {}).get("data") or {}
    story.append(Paragraph(t["docs"], h2))
    rows = [[k, _esc(v)] for k, v in docs.items() if k != "declared_damages" and v]
    story.append(_table(rows or [[t["none"], ""]]))

    dmg = result.get("damage_analysis") or {}
    story.append(Paragraph(t["damage"], h2))
    det_rows = [["class", "confidence", "part"]] + [
        [d["class_name"], f"{d['confidence']:.2f}", d.get("vehicle_part") or "n/a"]
        for img in dmg.get("per_image", []) for d in img.get("detections", [])
    ]
    story.append(_table(det_rows if len(det_rows) > 1 else [[t["none"]]], header=len(det_rows) > 1))
    for img in dmg.get("per_image", [])[:2]:
        annotated = img.get("annotated_image")
        if annotated and Path(annotated).exists():
            story += [Spacer(1, 6), Image(annotated, width=10 * cm, height=7 * cm, kind="proportional")]

    pol = result.get("policy_analysis") or {}
    story.append(Paragraph(f"{t['policy']} – {_esc(pol.get('coverage', 'n/a'))}", h2))
    for c in pol.get("applicable_clauses", []):
        story.append(Paragraph(f"<b>Clause {_esc(c.get('clause'))}</b> ({_esc(c.get('type'))}, p.{_esc(c.get('page'))}) : "
                               f"{_esc(c.get('reason'))}", styles["Normal"]))
        if c.get("quote"):
            story.append(Paragraph(f"« {_esc(c['quote'])} »", small))

    fr = result.get("fraud_analysis") or {}
    story.append(Paragraph(f"{t['fraud']} – {_esc(fr.get('risk_level', 'n/a'))} ({_esc(fr.get('fraud_score', 'n/a'))}/100)", h2))
    for ind in fr.get("indicators", []):
        story.append(Paragraph(f"• {_esc(ind['type'])} : {_esc(ind['description'])}", styles["Normal"]))
    story += [Spacer(1, 14), Paragraph(t["note"], small)]
    doc.build(story)
    return str(output_path)


def _table(rows, header=False):
    table = Table(rows, hAlign="LEFT")
    style = [("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey), ("FONTSIZE", (0, 0), (-1, -1), 9),
             ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke))
    table.setStyle(TableStyle(style))
    return table
