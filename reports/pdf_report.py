"""
pdf_report.py — Generates a polished PDF report using ReportLab with embedded matplotlib charts.
"""

import logging
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent.parent / "reports" / "output"
TEMP_DIR = Path(__file__).parent.parent / "reports" / "output" / "temp"

# Colors
COLOR_PRIMARY = colors.HexColor("#1F497D")  # Classic Navy
COLOR_SECONDARY = colors.HexColor("#DCE6F1")
COLOR_TEXT = colors.HexColor("#333333")
COLOR_ACCENT = colors.HexColor("#E26B0A")

class NumberedCanvas(canvas.Canvas):
    """Canvas for multi-pass page numbering and professional header/footer."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, page_count):
        # We don't want headers/footers on the cover page (Page 1)
        if self._pageNumber == 1:
            return
            
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(COLOR_TEXT)
        
        # Header
        self.drawString(54, 750, "Retail Sales & Financial KPI Report")
        self.setStrokeColor(colors.HexColor("#D9D9D9"))
        self.setLineWidth(0.5)
        self.line(54, 742, 558, 742)
        
        # Footer
        self.line(54, 55, 558, 55)
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 40, page_text)
        self.drawString(54, 40, "CONFIDENTIAL — Internal Use Only")
        
        self.restoreState()

def generate_trend_chart(engine) -> Path:
    """Generates the trend chart PNG to embed in the PDF."""
    df = pd.read_sql("SELECT period, net_revenue FROM vw_monthly_revenue ORDER BY period", engine)
    
    plt.figure(figsize=(7, 3.5))
    plt.plot(df['period'], df['net_revenue'] / 1e5, marker='o', color='#1F497D', linewidth=2.5, label='Net Revenue')
    plt.title('Monthly Net Revenue Trend (Lakhs INR)', fontsize=12, fontweight='bold', color='#1F497D')
    plt.xlabel('Period', fontsize=10)
    plt.ylabel('Net Revenue (Lakhs)', fontsize=10)
    plt.grid(True, linestyle='--', alpha=0.5)
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    chart_path = TEMP_DIR / "temp_trend_chart.png"
    plt.savefig(chart_path, dpi=300)
    plt.close()
    return chart_path

def create_pdf_report(engine) -> Path:
    """Generates the styled PDF report."""
    logger.info("Generating PDF report...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
    pdf_path = OUTPUT_DIR / "Retail_Sales_KPI_Report.pdf"
    
    # Page template setup (letter size: 612 x 792 pt, 0.75 in / 54 pt margins)
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=72,
        bottomMargin=72
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CoverTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=28,
        leading=34,
        textColor=COLOR_PRIMARY,
        spaceAfter=15
    )
    subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=14,
        leading=18,
        textColor=COLOR_TEXT,
        spaceAfter=30
    )
    heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=20,
        textColor=COLOR_PRIMARY,
        spaceBefore=15,
        spaceAfter=10,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=COLOR_TEXT,
        spaceAfter=12
    )
    
    story = []
    
    # ------------------------------------------------------------
    # Page 1: Cover Page
    # ------------------------------------------------------------
    story.append(Spacer(1, 150))
    story.append(Paragraph("Retail Sales & Financial<br/>KPI Performance Report", title_style))
    story.append(Paragraph("End-to-End Analytics Pipeline Performance Insights", subtitle_style))
    
    # Color bar accent
    d_table = Table([[""]], colWidths=[504], rowHeights=[6])
    d_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), COLOR_ACCENT),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(d_table)
    story.append(Spacer(1, 200))
    
    story.append(Paragraph("<b>Report Generated:</b> Automate Schedule Run<br/><b>Target:</b> Sales & Segment Performance Review", body_style))
    story.append(PageBreak())
    
    # ------------------------------------------------------------
    # Page 2: Executive Summary & Trends
    # ------------------------------------------------------------
    story.append(Paragraph("Executive Summary & Performance KPIs", heading_style))
    story.append(Paragraph("Below is a summary of the high-level financial metrics extracted from the SQL analytics database, tracking returns, sales values, discount averages, and general transaction volumes.", body_style))
    
    # Fetch data
    df_exec = pd.read_sql("SELECT * FROM vw_exec_summary", engine)
    if not df_exec.empty:
        row = df_exec.iloc[0]
        
        # Prepare table data
        table_data = [
            [Paragraph("<b>KPI Metric</b>", body_style), Paragraph("<b>Value</b>", body_style)],
            ["Gross Sales Value", f"INR {row['total_gross_sales']:,.2f}"],
            ["Net Revenue Generated", f"INR {row['total_net_revenue']:,.2f}"],
            ["Total Discounts Offered", f"INR {row['total_discounts']:,.2f}"],
            ["Total Returns Value", f"INR {row['total_returns']:,.2f}"],
            ["Total Order Count", f"{row['total_orders']:,}"],
            ["Unique Customers", f"{row['total_customers']:,}"],
            ["Average Order Value (AOV)", f"INR {row['avg_order_value']:,.2f}"],
            ["Return Rate %", f"{row['return_rate_pct']:.2f}%"]
        ]
        
        t = Table(table_data, colWidths=[250, 250])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (1,0), COLOR_SECONDARY),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TEXTCOLOR', (0,0), (-1,-1), COLOR_TEXT),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F9F9F9")]),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#D9D9D9")),
        ]))
        story.append(t)
        
    story.append(Spacer(1, 15))
    story.append(PageBreak())
    
    # ------------------------------------------------------------
    # Page 3: Monthly Net Revenue Trend & Top Products
    # ------------------------------------------------------------
    story.append(Paragraph("Financial Trend Analysis", heading_style))
    
    # Generate and embed trend chart
    chart_img_path = generate_trend_chart(engine)
    story.append(Image(str(chart_img_path), width=480, height=240))
    story.append(Spacer(1, 15))
    
    # Top Products Table
    story.append(Paragraph("Top 5 Performing Products", heading_style))
    df_prod = pd.read_sql("""
        SELECT product_name, category, units_sold, net_revenue 
        FROM vw_product_performance 
        ORDER BY net_revenue DESC 
        LIMIT 5
    """, engine)
    
    prod_table_data = [
        [Paragraph("<b>Product Name</b>", body_style), 
         Paragraph("<b>Category</b>", body_style), 
         Paragraph("<b>Units Sold</b>", body_style), 
         Paragraph("<b>Net Revenue</b>", body_style)]
    ]
    for _, prow in df_prod.iterrows():
        prod_table_data.append([
            prow['product_name'][:35] + ("..." if len(prow['product_name']) > 35 else ""),
            prow['category'],
            f"{int(prow['units_sold']):,}",
            f"INR {prow['net_revenue']:,.2f}"
        ])
        
    t_prod = Table(prod_table_data, colWidths=[200, 100, 80, 120])
    t_prod.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_SECONDARY),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F9F9F9")]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#D9D9D9")),
    ]))
    story.append(t_prod)

    # Build PDF using NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    
    # Clean up temp directory
    try:
        if chart_img_path.exists():
            chart_img_path.unlink()
        if TEMP_DIR.exists():
            TEMP_DIR.rmdir()
    except Exception as e:
        logger.warning(f"Error cleaning up temp directory: {e}")
        
    logger.info(f"PDF report created successfully at: {pdf_path}")
    return pdf_path
