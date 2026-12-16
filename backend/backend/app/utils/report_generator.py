from __future__ import annotations

from html import escape
from io import BytesIO
from typing import Any
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_csv_bytes(df: pd.DataFrame) -> bytes:
    buffer = BytesIO()
    df.to_csv(buffer, index=False)
    return buffer.getvalue()


def generate_pdf_report(
    title: str,
    dataset_meta: dict[str, Any],
    aggregations: dict[str, Any],
    risk_summary: list[dict[str, Any]] | None = None,
    forecast_summary: list[dict[str, Any]] | None = None,
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=title)
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    elements.append(Paragraph(f"<b>{escape(str(title))}</b>", styles["Title"]))
    elements.append(Spacer(1, 10))

    source_label = escape(str(dataset_meta.get("source_type", "Unknown")))
    dataset_name = escape(str(dataset_meta.get("name", "N/A")))
    elements.append(
        Paragraph(
            f"Dataset: {dataset_name} | Source: <b>{source_label}</b> | "
            f"Rows: {dataset_meta.get('row_count', 0)} | "
            f"Total Cases: {aggregations.get('total_cases', 0)}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 14))

    # Top States Table
    elements.append(Paragraph("<b>State-wise Cybercrime Summary (Top 10)</b>", styles["Heading2"]))
    state_rows = [["State", "Total Cases", "Financial Loss"]]
    for item in aggregations.get("by_state", [])[:10]:
        state_rows.append(
            [str(item["state"]), str(item["total_cases"]), f"{item['total_loss']:,.2f}"]
        )
    t1 = Table(state_rows, hAlign="LEFT")
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(t1)
    elements.append(Spacer(1, 14))

    # Top Categories Table
    elements.append(Paragraph("<b>Category-wise Cybercrime Summary (Top 10)</b>", styles["Heading2"]))
    cat_rows = [["Category", "Total Cases", "Financial Loss"]]
    for item in aggregations.get("by_category", [])[:10]:
        cat_rows.append(
            [str(item["category"]), str(item["total_cases"]), f"{item['total_loss']:,.2f}"]
        )
    t2 = Table(cat_rows, hAlign="LEFT")
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(t2)

    if risk_summary:
        elements.append(Spacer(1, 14))
        elements.append(Paragraph("<b>Risk Analysis Summary</b>", styles["Heading2"]))
        risk_rows = [["State", "Risk Score", "Risk Level"]]
        for r in risk_summary[:10]:
            risk_rows.append([str(r["state"]), str(r["risk_score"]), str(r["risk_level"])])
        t3 = Table(risk_rows, hAlign="LEFT")
        t3.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7f1d1d")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        elements.append(t3)

    if forecast_summary:
        elements.append(Spacer(1, 14))
        elements.append(Paragraph("<b>Recent Forecast History</b>", styles["Heading2"]))
        for f in forecast_summary[:5]:
            elements.append(
                Paragraph(
                    f"- {escape(str(f['state']))} | {escape(str(f['category']))} "
                    f"({escape(str(f['forecast_period']))}): "
                    f"{f['predicted_cases']} cases [{escape(str(f['model_name']))}]",
                    styles["Normal"],
                )
            )

    doc.build(elements)
    return buffer.getvalue()
