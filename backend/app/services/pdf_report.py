from datetime import datetime, timezone
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.schemas import ReadinessDashboardResponse


def _safe_text(text: str) -> str:
    """Sanitize characters for standard Latin-1 PDF fonts."""
    return (
        (text or "")
        .replace("—", "-")
        .replace("–", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("→", "->")
        .encode("latin-1", errors="replace")
        .decode("latin-1")
    )


def generate_readiness_pdf(dashboard: ReadinessDashboardResponse) -> bytes:
    """Generate a crisp, executive Readiness Dashboard PDF report without deprecation warnings."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header Banner
    pdf.set_fill_color(67, 56, 202)
    pdf.rect(0, 0, 210, 32, style="F")
    pdf.set_xy(14, 9)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 8, "DeploySense AI - Readiness Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 10)
    generated_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf.cell(
        0,
        6,
        _safe_text(f"Generated: {generated_str}  |  Target Role: {dashboard.account_name}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    # Candidate Summary & ACPS Score Card
    pdf.set_y(40)
    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(14, 40, 182, 38, style="DF")

    pdf.set_xy(18, 44)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(120, 7, _safe_text(dashboard.associate_name), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_x(18)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(120, 6, _safe_text(f"Role: {dashboard.role}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_x(18)
    deploy_txt = "Approved for Deployment" if dashboard.deployment_approved else "Pending Manager Sign-Off"
    pdf.cell(120, 6, _safe_text(f"Status: {dashboard.readiness_status}  ({deploy_txt})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_x(18)
    sched_txt = (
        f"Study Plan: {dashboard.schedule_completed_days}/{dashboard.schedule_total_days} days"
        if dashboard.schedule_total_days > 0
        else "Study Plan: Not generated yet"
    )
    if dashboard.booked_slot_summary:
        sched_txt += f"  |  Slot: {dashboard.booked_slot_summary}"
    pdf.cell(120, 6, _safe_text(sched_txt), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Score Box
    is_ready = dashboard.readiness_status == "Ready for Client"
    if is_ready:
        pdf.set_fill_color(220, 252, 231)
        pdf.set_text_color(22, 101, 52)
    else:
        pdf.set_fill_color(254, 243, 199)
        pdf.set_text_color(146, 64, 14)

    pdf.rect(145, 44, 46, 30, style="F")
    pdf.set_xy(145, 48)
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(46, 11, f"{dashboard.acps_score}%", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(145)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(46, 6, f"READINESS (BAR {dashboard.threshold}%)", align="C")

    # Recommendation
    pdf.set_y(84)
    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Executive Recommendation", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(71, 85, 105)
    pdf.multi_cell(182, 5.5, _safe_text(dashboard.recommendation))

    # Skill-by-Skill Progress Table
    pdf.ln(5)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Skill-by-Skill Readiness Breakdown", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not dashboard.skill_heatmap:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 7, "No skills mapped yet. Add a Job Description and your skills in Step 1.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.set_fill_color(241, 245, 249)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(65, 8, "Skill", border=1, fill=True)
        pdf.cell(25, 8, "Weight", border=1, align="C", fill=True)
        pdf.cell(52, 8, "Mastery Progress", border=1, align="C", fill=True)
        pdf.cell(20, 8, "Score", border=1, align="C", fill=True)
        pdf.cell(20, 8, "Status", border=1, align="C", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("Helvetica", "", 9)
        for item in dashboard.skill_heatmap:
            y_top = pdf.get_y()
            pdf.set_text_color(15, 23, 42)
            pdf.cell(65, 9, _safe_text(item.skill[:32]), border=1)
            pdf.cell(25, 9, f"{int(item.weight * 100)}%", border=1, align="C")
            pdf.cell(52, 9, "", border=1)

            bar_x = 14 + 65 + 25 + 4
            bar_y = y_top + 3
            pdf.set_fill_color(226, 232, 240)
            pdf.rect(bar_x, bar_y, 44, 3, style="F")
            fill_w = max(1.0, (min(100.0, item.bkt_mastery) / 100.0) * 44)
            if item.status == "Ready":
                pdf.set_fill_color(16, 185, 129)
            elif item.status == "Borderline":
                pdf.set_fill_color(245, 158, 11)
            else:
                pdf.set_fill_color(239, 68, 68)
            pdf.rect(bar_x, bar_y, fill_w, 3, style="F")

            pdf.set_xy(14 + 65 + 25 + 52, y_top)
            pdf.cell(20, 9, f"{item.bkt_mastery}%", border=1, align="C")
            pdf.cell(20, 9, item.status, border=1, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Recent Proctored & Practice Evaluations
    pdf.ln(6)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Recent Assessments & Interviews", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not dashboard.recent_evaluations:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 7, "No practice or proctored assessments recorded yet.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.set_fill_color(241, 245, 249)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(64, 8, "Skill Topic", border=1, fill=True)
        pdf.cell(28, 8, "Code Tests", border=1, align="C", fill=True)
        pdf.cell(36, 8, "Proctoring", border=1, align="C", fill=True)
        pdf.cell(24, 8, "Score", border=1, align="C", fill=True)
        pdf.cell(30, 8, "Decision", border=1, align="C", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("Helvetica", "", 9)
        for ev in dashboard.recent_evaluations[:8]:
            pdf.set_text_color(15, 23, 42)
            proc_txt = f"Yes ({int(ev.integrity_score)}%)" if ev.proctored else "Practice"
            pdf.cell(64, 8, _safe_text(ev.skill_topic[:32]), border=1)
            pdf.cell(28, 8, "Passed" if ev.code_passed else "Failed", border=1, align="C")
            pdf.cell(36, 8, proc_txt, border=1, align="C")
            pdf.cell(24, 8, f"{ev.consensus_score}%", border=1, align="C")
            pdf.cell(30, 8, ev.decision, border=1, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    return bytes(pdf.output())
