"""
excel_report.py — Generates a highly stylized multi-sheet Excel workbook.
Includes Executive Summary, Monthly Trends, Top Products, Regional Performance, etc.
"""

import logging
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.chart import BarChart, LineChart, Reference

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent.parent / "reports" / "output"

# Styles Constants
FONT_FAMILY = "Segoe UI"
COLOR_PRIMARY = "1F497D"  # Classic Navy
COLOR_SECONDARY = "DCE6F1"  # Light Ice Blue
COLOR_ACCENT = "E26B0A"  # Warm Amber/Orange
COLOR_LIGHT_GRAY = "F2F2F2"
COLOR_BORDER = "D9D9D9"

def style_header_cell(cell):
    cell.font = Font(name=FONT_FAMILY, size=11, bold=True, color="FFFFFF")
    cell.fill = PatternFill(start_color=COLOR_PRIMARY, end_color=COLOR_PRIMARY, fill_type="solid")
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

def style_data_cell(cell, is_even=False, num_format=None):
    cell.font = Font(name=FONT_FAMILY, size=10)
    cell.alignment = Alignment(vertical="center")
    
    # Zebra striping
    if is_even:
        cell.fill = PatternFill(start_color=COLOR_LIGHT_GRAY, end_color=COLOR_LIGHT_GRAY, fill_type="solid")
        
    thin_border = Border(
        left=Side(style='thin', color=COLOR_BORDER),
        right=Side(style='thin', color=COLOR_BORDER),
        top=Side(style='thin', color=COLOR_BORDER),
        bottom=Side(style='thin', color=COLOR_BORDER)
    )
    cell.border = thin_border
    if num_format:
        cell.number_format = num_format

def create_excel_report(engine) -> Path:
    """Generates the multi-sheet Excel workbook."""
    logger.info("Generating Excel report...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    wb = Workbook()
    
    # ------------------------------------------------------------
    # 1. Executive Summary Sheet
    # ------------------------------------------------------------
    ws_exec = wb.active
    ws_exec.title = "Executive Summary"
    ws_exec.views.sheetView[0].showGridLines = True
    
    # Fetch executive metrics
    df_exec = pd.read_sql("SELECT * FROM vw_exec_summary", engine)
    
    # Add title block
    ws_exec.merge_cells("A1:E1")
    title_cell = ws_exec["A1"]
    title_cell.value = "Retail Sales & Financial KPI Report"
    title_cell.font = Font(name=FONT_FAMILY, size=18, bold=True, color="FFFFFF")
    title_cell.fill = PatternFill(start_color=COLOR_PRIMARY, end_color=COLOR_PRIMARY, fill_type="solid")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws_exec.row_dimensions[1].height = 40
    
    # KPIs layout
    if not df_exec.empty:
        row = df_exec.iloc[0]
        kpis = [
            ("Total Gross Sales", row["total_gross_sales"], "₹#,##0.00"),
            ("Total Net Revenue", row["total_net_revenue"], "₹#,##0.00"),
            ("Total Returns", row["total_returns"], "₹#,##0.00"),
            ("Total Orders", row["total_orders"], "#,##0"),
            ("Total Customers", row["total_customers"], "#,##0"),
            ("Average Order Value", row["avg_order_value"], "₹#,##0.00"),
            ("Return Rate", row["return_rate_pct"] / 100.0, "0.0%"),
            ("Discount Rate", row["discount_rate_pct"] / 100.0, "0.0%"),
        ]
        
        ws_exec.cell(row=3, column=1, value="Key Performance Indicator").font = Font(name=FONT_FAMILY, size=11, bold=True)
        ws_exec.cell(row=3, column=2, value="Value").font = Font(name=FONT_FAMILY, size=11, bold=True)
        
        for idx, (label, val, fmt) in enumerate(kpis, start=4):
            c_label = ws_exec.cell(row=idx, column=1, value=label)
            c_val = ws_exec.cell(row=idx, column=2, value=val)
            style_data_cell(c_label, is_even=idx%2==0)
            style_data_cell(c_val, is_even=idx%2==0, num_format=fmt)
            c_val.alignment = Alignment(horizontal="right")
    
    # Auto-adjust column widths
    ws_exec.column_dimensions["A"].width = 25
    ws_exec.column_dimensions["B"].width = 20

    # ------------------------------------------------------------
    # 2. Monthly Performance Sheet
    # ------------------------------------------------------------
    ws_month = wb.create_sheet(title="Monthly Performance")
    ws_month.views.sheetView[0].showGridLines = True
    df_month = pd.read_sql("SELECT period, total_orders, net_revenue FROM vw_monthly_revenue", engine)
    
    # Write Headers
    ws_month.append(["Month", "Total Orders", "Net Revenue"])
    for cell in ws_month[1]:
        style_header_cell(cell)
        
    for r_idx, row in enumerate(dataframe_to_rows(df_month, index=False, header=False), start=2):
        ws_month.append(row)
        style_data_cell(ws_month.cell(row=r_idx, column=1))
        style_data_cell(ws_month.cell(row=r_idx, column=2), num_format="#,##0")
        style_data_cell(ws_month.cell(row=r_idx, column=3), num_format="₹#,##0.00")
        
    # Chart
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Net Revenue by Month"
    chart.y_axis.title = "Revenue (INR)"
    chart.x_axis.title = "Month"
    
    data = Reference(ws_month, min_col=3, min_row=1, max_row=len(df_month)+1)
    cats = Reference(ws_month, min_col=1, min_row=2, max_row=len(df_month)+1)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    chart.width = 16
    chart.height = 10
    ws_month.add_chart(chart, "E2")

    # ------------------------------------------------------------
    # 3. Product Performance Sheet
    # ------------------------------------------------------------
    ws_prod = wb.create_sheet(title="Top Products")
    ws_prod.views.sheetView[0].showGridLines = True
    df_prod = pd.read_sql("""
        SELECT product_code, product_name, category, units_sold, net_revenue 
        FROM vw_product_performance 
        ORDER BY net_revenue DESC 
        LIMIT 10
    """, engine)
    
    ws_prod.append(["Code", "Product Name", "Category", "Units Sold", "Net Revenue"])
    for cell in ws_prod[1]:
        style_header_cell(cell)
        
    for r_idx, row in enumerate(dataframe_to_rows(df_prod, index=False, header=False), start=2):
        ws_prod.append(row)
        style_data_cell(ws_prod.cell(row=r_idx, column=1))
        style_data_cell(ws_prod.cell(row=r_idx, column=2))
        style_data_cell(ws_prod.cell(row=r_idx, column=3))
        style_data_cell(ws_prod.cell(row=r_idx, column=4), num_format="#,##0")
        style_data_cell(ws_prod.cell(row=r_idx, column=5), num_format="₹#,##0.00")
        
    ws_prod.column_dimensions["A"].width = 15
    ws_prod.column_dimensions["B"].width = 30
    ws_prod.column_dimensions["C"].width = 18
    ws_prod.column_dimensions["D"].width = 12
    ws_prod.column_dimensions["E"].width = 18

    # ------------------------------------------------------------
    # 4. Regional Performance Sheet
    # ------------------------------------------------------------
    ws_reg = wb.create_sheet(title="Regional Analysis")
    ws_reg.views.sheetView[0].showGridLines = True
    df_reg = pd.read_sql("""
        SELECT region, category, SUM(net_revenue) as net_revenue 
        FROM vw_regional_performance 
        GROUP BY region, category
        ORDER BY region, net_revenue DESC
    """, engine)
    
    ws_reg.append(["Region", "Category", "Net Revenue"])
    for cell in ws_reg[1]:
        style_header_cell(cell)
        
    for r_idx, row in enumerate(dataframe_to_rows(df_reg, index=False, header=False), start=2):
        ws_reg.append(row)
        style_data_cell(ws_reg.cell(row=r_idx, column=1))
        style_data_cell(ws_reg.cell(row=r_idx, column=2))
        style_data_cell(ws_reg.cell(row=r_idx, column=3), num_format="₹#,##0.00")
        
    ws_reg.column_dimensions["A"].width = 15
    ws_reg.column_dimensions["B"].width = 18
    ws_reg.column_dimensions["C"].width = 18

    # Save
    report_path = OUTPUT_DIR / "Retail_Sales_KPI_Report.xlsx"
    wb.save(report_path)
    logger.info(f"Excel report created successfully at: {report_path}")
    return report_path
