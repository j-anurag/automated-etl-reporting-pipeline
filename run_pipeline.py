"""
run_pipeline.py — CLI orchestrator running the full ingestion, validation, transform, and load steps, followed by report generation.
"""

import sys
import logging
from dotenv import load_dotenv
import pandas as pd

from pipeline.generate import generate_and_save
from pipeline.validate import validate
from pipeline.transform import transform, save_processed
from pipeline.load import load_data, get_db_engine
from reports.excel_report import create_excel_report
from reports.pdf_report import create_pdf_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("run_pipeline")

def main():
    load_dotenv()
    
    logger.info("Starting SQL Analytics Pipeline...")
    
    try:
        # Step 1: Ingest (Generate data if not exists)
        logger.info("[1/5] Ingesting/Generating Raw Retail Data...")
        raw_csv_path = generate_and_save()
        logger.info(f"Raw data ready at: {raw_csv_path}")
        
        # Step 2: Validate
        logger.info("[2/5] Running Schema and Business Rule Validation...")
        raw_df = pd.read_csv(raw_csv_path)
        clean_df, report = validate(raw_df)
        logger.info(f"Validation summary: {report.passed_count} rows passed, {report.failed_count} rows failed.")
        
        # Step 3: Transform
        logger.info("[3/5] Transforming Raw Data into Dim/Fact Schema...")
        tables = transform(clean_df)
        save_processed(tables)
        
        # Step 4: Load to PostgreSQL
        logger.info("[4/5] Loading Dim/Fact data into PostgreSQL...")
        load_data(tables)
        
        # Step 5: Report Generation
        logger.info("[5/5] Generating Excel and PDF Analytics Reports...")
        engine = get_db_engine()
        excel_path = create_excel_report(engine)
        pdf_path = create_pdf_report(engine)
        
        logger.info("=" * 60)
        logger.info("ETL Pipeline & Report Generation Completed Successfully!")
        logger.info(f"  Excel: {excel_path}")
        logger.info(f"  PDF: {pdf_path}")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
