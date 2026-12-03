from io import BytesIO
from datetime import date, datetime
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NO_DATA = "Not available (zero denominator)"


def _display_value(key, value):
    if value is None:
        return NO_DATA if key.endswith("_pct") or key == "term_gpa" else ""
    if key.endswith("_pct"):
        return f"{value:.2f}%"
    return str(value)


def _spreadsheet_value(key, value):
    if value is None:
        return NO_DATA if key.endswith("_pct") or key == "term_gpa" else ""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if not isinstance(value, (int, float, str, bool)):
        return str(value)
    return value


def _label(value):
    return value.replace("_", " ").strip().title()


def _safe_paragraph(value):
    return escape(_display_value("", value))


def _pdf_table(rows, widths, header=True):
    style = [
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    return Table(rows, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT", style=TableStyle(style))


def build_academic_kpi_pdf(report):
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="StuBase Academic KPI Report",
        author="StuBase Management System",
    )
    styles = getSampleStyleSheet()
    section_style = ParagraphStyle(
        "KpiReportSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#1F2937"),
        spaceBefore=5 * mm,
        spaceAfter=2 * mm,
    )
    body_style = ParagraphStyle(
        "KpiReportBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        alignment=TA_LEFT,
    )
    story = [
        Paragraph("Academic KPI Report", styles["Title"]),
        Paragraph(
            "Generated (UTC): " + _safe_paragraph(report["generated_at"]),
            body_style,
        ),
    ]

    filters = report["filters"]
    scope_rows = [["Scope", "Value"]]
    for key in (
        "academic_year_name",
        "academic_year_id",
        "semester_name",
        "semester_id",
        "department_id",
        "period_start",
        "period_end",
    ):
        value = filters.get(key)
        if value is not None:
            scope_rows.append([_label(key), _safe_paragraph(value)])
    if len(scope_rows) == 1:
        scope_rows.append(["Period", "No period scope"])
    story.extend(
        [
            Paragraph("Report scope", section_style),
            _pdf_table(scope_rows, [58 * mm, 115 * mm]),
            Paragraph("Academic metrics", section_style),
        ]
    )

    metric_rows = [["Metric", "Value"]]
    for key, value in report["metrics"].items():
        metric_rows.append(
            [_label(key), _safe_paragraph(_display_value(key, value))]
        )
    story.append(_pdf_table(metric_rows, [95 * mm, 78 * mm]))

    story.append(Paragraph("Enrollment intake by month (UTC)", section_style))
    intake_rows = [["Month", "Enrollment records"]]
    intake_rows.extend(
        [
            [_safe_paragraph(item["month"]), item["enrollment_count"]]
            for item in report["enrollment_intake_by_month"]
        ]
    )
    if len(intake_rows) == 1:
        intake_rows.append(["No enrollment records", 0])
    story.append(_pdf_table(intake_rows, [95 * mm, 78 * mm]))

    story.append(Paragraph("Published grade distribution", section_style))
    grade_rows = [["Letter grade", "Grade count", "Percentage"]]
    grade_rows.extend(
        [
            [
                _safe_paragraph(item["letter_grade"]),
                item["grade_count"],
                f"{item['percentage']:.2f}%",
            ]
            for item in report["published_grade_distribution"]
        ]
    )
    if len(grade_rows) == 1:
        grade_rows.append(["No published letter grades", 0, NO_DATA])
    story.append(
        _pdf_table(grade_rows, [57 * mm, 58 * mm, 58 * mm])
    )

    story.append(Paragraph("Current enrollment by semester", section_style))
    semester_rows = [
        [
            "Semester",
            "Active enrollments",
            "Distinct students",
        ]
    ]
    semester_rows.extend(
        [
            [
                _safe_paragraph(
                    f"{item['semester_name']} ({item['semester_number']})"
                ),
                item["active_course_enrollments"],
                item["active_student_headcount"],
            ]
            for item in report["current_enrollments_by_semester"]
        ]
    )
    if len(semester_rows) == 1:
        semester_rows.append(["No semester enrollment data", 0, 0])
    story.append(
        _pdf_table(semester_rows, [65 * mm, 54 * mm, 54 * mm])
    )

    story.append(Paragraph("Methodology and limitations", section_style))
    story.extend(
        Paragraph(_safe_paragraph(line), body_style)
        for line in report["methodology"]
    )
    story.append(
        Spacer(1, 3 * mm)
    )
    story.append(
        Paragraph(
            "Metric definitions: docs/analytics-kpi-definitions.md",
            body_style,
        )
    )
    document.build(story)
    buffer.seek(0)
    return buffer


def _write_rows(sheet, rows):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
        cell.alignment = Alignment(vertical="top")
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(cell.value, str):
                cell.data_type = "s"
    if sheet.max_row > 1:
        sheet.auto_filter.ref = sheet.dimensions
    sheet.freeze_panes = "A2"
    for column_cells in sheet.columns:
        column_index = column_cells[0].column
        max_length = max(
            (len(str(cell.value or "")) for cell in column_cells),
            default=0,
        )
        sheet.column_dimensions[get_column_letter(column_index)].width = min(
            max(max_length + 2, 14),
            55,
        )


def build_academic_kpi_xlsx(report):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    workbook = Workbook()
    workbook.properties.creator = "StuBase Management System"
    workbook.properties.title = "Academic KPI Report"
    workbook.properties.subject = "Deterministic period-scoped academic KPIs"

    summary = workbook.active
    summary.title = "Summary"
    summary_rows = [
        ["Academic KPI Report", ""],
        ["Generated at (UTC)", report["generated_at"].isoformat()],
        ["Academic year", report["filters"].get("academic_year_name") or "Not specified"],
        ["Academic year ID", str(report["filters"].get("academic_year_id") or "")],
        ["Semester", report["filters"].get("semester_name") or "Not specified"],
        ["Semester ID", str(report["filters"].get("semester_id") or "")],
        ["Department ID", str(report["filters"].get("department_id") or "")],
        ["Period start", str(report["filters"].get("period_start") or "")],
        ["Period end", str(report["filters"].get("period_end") or "")],
        [],
        ["Metric", "Value"],
    ]
    summary_rows.extend(
        [
            [_label(key), _spreadsheet_value(key, value)]
            for key, value in report["metrics"].items()
        ]
    )
    _write_rows(summary, summary_rows)
    summary["A1"].font = Font(bold=True, size=16, color="1F2937")
    summary.auto_filter.ref = f"A11:B{summary.max_row}"
    summary.freeze_panes = "A12"
    for row_index, (key, value) in enumerate(report["metrics"].items(), start=12):
        if key.endswith("_pct") and isinstance(value, (int, float)):
            summary.cell(row=row_index, column=2).number_format = '0.00"%"'
        elif isinstance(value, Decimal):
            summary.cell(row=row_index, column=2).number_format = "0.00"

    intake = workbook.create_sheet("Enrollment Intake")
    _write_rows(
        intake,
        [
            ["Month (UTC)", "Enrollment records"],
            *[
                [item["month"], item["enrollment_count"]]
                for item in report["enrollment_intake_by_month"]
            ],
        ],
    )

    grades = workbook.create_sheet("Grade Distribution")
    _write_rows(
        grades,
        [
            ["Letter grade", "Grade count", "Percentage"],
            *[
                [
                    item["letter_grade"],
                    item["grade_count"],
                    item["percentage"],
                ]
                for item in report["published_grade_distribution"]
            ],
        ],
    )
    for cell in grades["C"][1:]:
        cell.number_format = '0.00"%"'

    semesters = workbook.create_sheet("Semester Enrollment")
    _write_rows(
        semesters,
        [
            [
                "Semester",
                "Semester number",
                "Active course enrollments",
                "Active student headcount",
            ],
            *[
                [
                    item["semester_name"],
                    item["semester_number"],
                    item["active_course_enrollments"],
                    item["active_student_headcount"],
                ]
                for item in report["current_enrollments_by_semester"]
            ],
        ],
    )

    methodology = workbook.create_sheet("Methodology")
    _write_rows(
        methodology,
        [
            ["Methodology and limitations"],
            *[[line] for line in report["methodology"]],
            ["Definitions", "docs/analytics-kpi-definitions.md"],
        ],
    )

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer
