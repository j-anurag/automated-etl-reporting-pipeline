"""
run_reports.py — Standalone report generator script.
"""

import sys
import logging
from dotenv import load_dotenv
from pipeline.load import get_db_engine
from reports.excel_report import create_excel_report
from reports.pdf_report import create_pdf_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("run_reports")

def main():
    load_dotenv()
    try:
        engine = get_db_engine()
        excel_path = create_excel_report(engine)
        pdf_path = create_pdf_report(engine)
        
        logger.info(f"Report Run Successful!")
        logger.info(f"  Excel: {excel_path}")
        logger.info(f"  PDF: {pdf_path}")
    except Exception as e:
        logger.error(f"Failed to generate reports: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
