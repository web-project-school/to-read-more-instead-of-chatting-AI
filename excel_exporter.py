"""Export SQL reading records to a styled RTL Arabic Excel workbook (.xlsx)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from backend.arabic_fmt import ARABIC_DAYS, format_arabic_time

try:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


class ExcelExporter:
    """Writes reading session rows to an RTL Arabic Excel spreadsheet."""

    HEADERS_AR = [
        "التاريخ",
        "اليوم",
        "رقم الجلسة",
        "وقت البدء",
        "وقت الانتهاء",
        "صفحة البداية",
        "صفحة النهاية",
        "عدد الصفحات",
        "المدة (بالدقائق)",
        "المدة (نص)",
        "صفحة/دقيقة",
        "إجمالي صفحات اليوم",
        "المتوسط اليومي للصفحات",
    ]

    def export(self, rows: list[dict[str, Any]], output_path: str | Path) -> Path:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        if HAS_OPENPYXL:
            return self._export_openpyxl(rows, target)
        return self._export_xlsxwriter(rows, target)

    def _row_values(self, rows: list[dict[str, Any]]) -> list[list[Any]]:
        daily_totals: dict[str, int] = {}
        daily_counts: dict[str, int] = {}
        for record in rows:
            date_str = str(record.get("date", ""))
            pages = int(record.get("pages_read", 0) or 0)
            daily_totals[date_str] = daily_totals.get(date_str, 0) + pages
            daily_counts[date_str] = daily_counts.get(date_str, 0) + 1

        num_days = len(daily_totals)
        avg_pages_per_day = (
            round(sum(daily_totals.values()) / num_days, 2) if num_days > 0 else 0.0
        )

        session_counters: dict[str, int] = {}
        out: list[list[Any]] = []
        for record in rows:
            date_str = str(record.get("date", ""))
            session_counters[date_str] = session_counters.get(date_str, 0) + 1
            session_num = session_counters[date_str]
            is_last_session_of_day = session_num == daily_counts[date_str]

            day_name = ""
            start_display = str(record.get("start_time", ""))
            end_display = str(record.get("end_time", ""))
            try:
                start_dt = datetime.fromisoformat(start_display)
                day_name = ARABIC_DAYS.get(start_dt.strftime("%A"), "")
                start_display = start_dt.strftime("%I:%M %p")
            except ValueError:
                pass
            if end_display:
                try:
                    end_dt = datetime.fromisoformat(end_display)
                    end_display = end_dt.strftime("%I:%M %p")
                except ValueError:
                    pass

            duration_min = float(record.get("duration_minutes", 0.0) or 0.0)
            duration_sec = duration_min * 60.0
            pages = int(record.get("pages_read", 0) or 0)
            ppm = round(pages / duration_min, 2) if duration_min > 0 else 0.0

            out.append(
                [
                    date_str,
                    day_name,
                    session_num,
                    start_display,
                    end_display,
                    record.get("start_page", ""),
                    record.get("end_page", ""),
                    pages,
                    round(duration_min, 2),
                    format_arabic_time(duration_sec),
                    ppm,
                    daily_totals.get(date_str, 0) if is_last_session_of_day else "",
                    avg_pages_per_day if is_last_session_of_day else "",
                ]
            )
        return out

    def _export_openpyxl(self, rows: list[dict[str, Any]], target: Path) -> Path:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "سجل القراءة"
        ws.views.sheetView[0].rightToLeft = True
        ws.append(self.HEADERS_AR)

        header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        alt_fill = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
        thin_border = Border(
            left=Side(style="thin", color="D9D9D9"),
            right=Side(style="thin", color="D9D9D9"),
            top=Side(style="thin", color="D9D9D9"),
            bottom=Side(style="thin", color="D9D9D9"),
        )

        for col_num in range(1, len(self.HEADERS_AR) + 1):
            cell = ws.cell(row=1, column=col_num)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        for row_idx, values in enumerate(self._row_values(rows), start=2):
            ws.append(values)
            for col_num in range(1, len(values) + 1):
                cell = ws.cell(row=row_idx, column=col_num)
                cell.font = Font(name="Segoe UI", size=10)
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = thin_border
                if row_idx % 2 == 1:
                    cell.fill = alt_fill

        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[get_column_letter(col[0].column)].width = max(max_len + 4, 12)

        wb.save(str(target))
        return target

    def _export_xlsxwriter(self, rows: list[dict[str, Any]], target: Path) -> Path:
        import xlsxwriter

        workbook = xlsxwriter.Workbook(str(target))
        try:
            sheet = workbook.add_worksheet("سجل القراءة")
            sheet.right_to_left()
            header_fmt = workbook.add_format(
                {"bold": True, "bg_color": "#1F4E79", "font_color": "#FFFFFF", "align": "center"}
            )
            cell_fmt = workbook.add_format({"align": "center"})
            for col_idx, header in enumerate(self.HEADERS_AR):
                sheet.write(0, col_idx, header, header_fmt)
            for row_idx, values in enumerate(self._row_values(rows), start=1):
                for col_idx, value in enumerate(values):
                    sheet.write(row_idx, col_idx, value, cell_fmt)
        finally:
            workbook.close()
        return target
