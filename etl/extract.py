import os
import json
import logging
import pdfplumber
import camelot
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/etl.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Paths
PDF_PATH = os.path.join("data", "raw", "State-of-the-Cyber-Security-Sector-in-Ireland-2022-Report.pdf")
TEXT_OUTPUT_PATH = os.path.join("data", "raw_text.json")
TABLE_OUTPUT_PATH = os.path.join("data", "raw_tables.json")

def extract_text() -> List[Dict[str, Any]]:
    """Extracts text from each page using pdfplumber."""
    logger.info("Starting text extraction with pdfplumber...")
    extracted_data = []
    
    try:
        with pdfplumber.open(PDF_PATH) as pdf:
            total_pages = len(pdf.pages)
            logger.info(f"PDF opened successfully. Total pages: {total_pages}")
            
            for i, page in enumerate(pdf.pages):
                page_number = i + 1
                text = page.extract_text()
                
                if text:
                    extracted_data.append({
                        "content": text.strip(),
                        "page": page_number,
                        "type": "text"
                    })
                
                if page_number % 10 == 0 or page_number == total_pages:
                    logger.info(f"Processed text for page {page_number}/{total_pages}")
                    
    except Exception as e:
        logger.error(f"Error during text extraction: {str(e)}")
        raise

    return extracted_data

def extract_tables() -> List[Dict[str, Any]]:
    """Extracts tables using Camelot with fallback to pdfplumber."""
    logger.info("Starting table extraction...")
    all_tables = []
    
    # Track which pages have tables to avoid duplicates if possible
    # but the requirement says extract all tables.
    
    try:
        logger.info("Attempting extraction with Camelot (Lattice)...")
        # Lattice is good for tables with lines
        tables_lattice = camelot.read_pdf(PDF_PATH, pages='all', flavor='lattice')
        logger.info(f"Camelot Lattice found {len(tables_lattice)} tables.")
        
        for table in tables_lattice:
            df = table.df
            # Normalize: Convert dataframe to list of lists (rows)
            all_tables.append({
                "page": table.page,
                "data": df.values.tolist(),
                "accuracy": table.accuracy,
                "source": "camelot_lattice"
            })

        logger.info("Attempting extraction with Camelot (Stream)...")
        # Stream is good for tables without lines
        tables_stream = camelot.read_pdf(PDF_PATH, pages='all', flavor='stream')
        logger.info(f"Camelot Stream found {len(tables_stream)} tables.")
        
        for table in tables_stream:
            df = table.df
            all_tables.append({
                "page": table.page,
                "data": df.values.tolist(),
                "accuracy": table.accuracy,
                "source": "camelot_stream"
            })

    except Exception as e:
        logger.warning(f"Camelot extraction failed or partially failed: {str(e)}. Falling back to pdfplumber...")
        
        # Fallback to pdfplumber
        try:
            with pdfplumber.open(PDF_PATH) as pdf:
                for i, page in enumerate(pdf.pages):
                    p_tables = page.extract_tables()
                    if p_tables:
                        for table_data in p_tables:
                            all_tables.append({
                                "page": i + 1,
                                "data": table_data,
                                "source": "pdfplumber_fallback"
                            })
            logger.info("pdfplumber fallback extraction completed.")
        except Exception as fe:
            logger.error(f"Fallback extraction also failed: {str(fe)}")

    return all_tables

def run_etl():
    """Main ETL runner."""
    if not os.path.exists(PDF_PATH):
        logger.error(f"PDF file not found at {PDF_PATH}")
        return

    # 1. Extract Text
    text_data = extract_text()
    with open(TEXT_OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(text_data, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved {len(text_data)} text entries to {TEXT_OUTPUT_PATH}")

    # 2. Extract Tables
    table_data = extract_tables()
    with open(TABLE_OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(table_data, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved {len(table_data)} table entries to {TABLE_OUTPUT_PATH}")

    logger.info("ETL processing complete.")

if __name__ == "__main__":
    run_etl()
