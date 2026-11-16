"""CSV and PDF exports for skill gap reports and interview results (shared by Flask and Streamlit)."""
import csv
import io
from datetime import datetime


def gap_csv(report):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Role", report["role"]])
    w.writerow(["Skill alignment %", report["alignment"]])
    w.writerow(["Estimated hours to close gaps", report["estimated_hours"]])
    w.writerow([])
    w.writerow(["Skill", "Status", "Priority", "Why it matters", "Practice task", "Course", "Provider", "Hours", "Cost", "Link"])
    for skill in report["matched"]:
        w.writerow([skill, "Have", "", "", "", "", "", "", "", ""])
    for gap in report["gaps"]:
        course = gap["courses"][0] if gap["courses"] else {}
        w.writerow([gap["skill"], "Missing", gap["priority"], gap["why"], gap["action"], course.get("title", ""), course.get("provider", ""),
                    course.get("hours", ""), course.get("cost", ""), course.get("url", "")])
    return "\ufeff" + out.getvalue()


def interview_csv(session, evaluations, answers):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Role", session["role"], "Type", session["interview_type"], "Score", f"{session.get('score')}/{session.get('max_score')}", "Percent", session.get("percent")])
    w.writerow([])
    w.writerow(["#", "Type", "Topic", "Question", "Your answer", "Score (0-10)", "Verdict", "Feedback"])
    for i, (q, ev) in enumerate(zip(session["questions"], evaluations)):
        w.writerow([i + 1, q["type"], q["topic"], q["question"], answers.get(i, ""), ev["score"], ev["verdict"], " | ".join(f for f in ev["feedback"] if f)])
    return "\ufeff" + out.getvalue()


def gap_pdf(report, name="CareerCast user"):
    """Return PDF bytes for a skill gap report (needs reportlab)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=styles["BodyText"], fontSize=8.5, leading=11)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=15 * mm, bottomMargin=15 * mm, title="CareerCast Skill Gap Report")
    story = [Paragraph("CareerCast: Skill Gap Report", styles["Title"]),
             Paragraph(f"{name} &middot; target role: <b>{report['role']}</b> &middot; {datetime.now():%d %b %Y}", styles["BodyText"]), Spacer(1, 6),
             Paragraph(f"Skill alignment: <b>{report['alignment']}%</b> ({len(report['matched'])} of {len(report['required'])} skills). "
                       f"Estimated {report['estimated_hours']} study hours (about {report['weeks_at_10h']} weeks at 10 h/week). {report['readiness']}", styles["BodyText"]), Spacer(1, 8)]
    story += [Paragraph("Skills you have", styles["Heading3"]), Paragraph(", ".join(report["matched"]) or "None yet", styles["BodyText"]), Spacer(1, 6),
              Paragraph("Skills to develop (priority order)", styles["Heading3"])]
    rows = [["Skill", "Priority", "Practice task", "Suggested course"]]
    for g in report["gaps"]:
        c = g["courses"][0] if g["courses"] else None
        rows.append([Paragraph(g["skill"], small), g["priority"], Paragraph(g["action"], small),
                     Paragraph(f"{c['title']} ({c['provider']}, {c['hours']} h, {c['cost']})" if c else "Search for a beginner course", small)])
    table = Table(rows, colWidths=[30 * mm, 18 * mm, 65 * mm, 63 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6558e8")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d5d9e8")), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f7fc")])]))
    story += [table, Spacer(1, 8), Paragraph("Requirements are a curated starter checklist, not live job postings. Verify against real job descriptions.", small)]
    doc.build(story)
    return buf.getvalue()


def recommendations_pdf(rows, name="CareerCast user"):
    """PDF of a Top-K recommendation table (rows from milestone2.ranking.rank_careers)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=15 * mm, bottomMargin=15 * mm, title="CareerCast Recommendations")
    data = [["#", "Career", "Composite", "Confidence %", "Skill alignment %", "Demand"]]
    data += [[r["rank"], r["career"], r["composite"], r["confidence"], r["alignment"], r["demand"]] for r in rows]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6558e8")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d5d9e8")), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    doc.build([Paragraph("CareerCast: Top-K Career Recommendations", styles["Title"]), Paragraph(f"{name} &middot; {datetime.now():%d %b %Y}", styles["BodyText"]),
               Spacer(1, 8), table, Spacer(1, 8),
               Paragraph("Composite score blends model output, skill alignment, market demand and salary fit. It is a ranking aid, not a probability of getting a job.", styles["BodyText"])])
    return buf.getvalue()
