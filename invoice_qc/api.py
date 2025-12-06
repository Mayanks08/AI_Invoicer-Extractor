"""
FastAPI application for Invoice QC Service.
Provides REST API endpoints for invoice validation and extraction.
"""

import os
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from typing import List
from pathlib import Path
import tempfile
import shutil

from invoice_qc.models import Invoice, ValidationSummary
from invoice_qc.extractor import InvoiceExtractor
from invoice_qc.validator import InvoiceValidator


# Load environment variables from .env file
def _load_env_file():
    """Load environment variables from .env file if it exists."""
    env_path = Path('.env')
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()

_load_env_file()

# Check if AI extraction is enabled
USE_AI = os.getenv('USE_AI_EXTRACTION', 'false').lower() == 'true'
AI_MODEL = os.getenv('AI_MODEL', 'gpt-4o')
USE_VISION = os.getenv('USE_VISION', 'true').lower() == 'true'

# Initialize FastAPI app
app = FastAPI(
    title="Invoice QC API",
    description="Invoice Extraction and Quality Control Service with AI support",
    version="1.0.0"
)

# Add CORS middleware to allow frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for web UI
static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def root():
    """
    Root endpoint - serves the web UI.
    
    Returns:
        HTML page with QC console interface
    """
    index_file = static_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Invoice QC API", "version": "1.0.0", "docs": "/docs"}


@app.get("/health")
async def health_check():
    """
    Health check endpoint with AI status.
    
    Returns:
        Status information including AI availability
    """
    ai_status = "disabled"
    if USE_AI:
        api_key = os.getenv('OPENAI_API_KEY')
        if api_key:
            ai_status = f"enabled ({AI_MODEL}, vision={'on' if USE_VISION else 'off'})"
        else:
            ai_status = "enabled but no API key"
    
    return {
        "status": "healthy",
        "service": "Invoice QC API",
        "version": "1.0.0",
        "ai_extraction": ai_status
    }


@app.post("/validate-json", response_model=ValidationSummary)
async def validate_json(invoices: List[Invoice]):
    """
    Validate a list of invoice objects.
    
    Args:
        invoices: List of Invoice objects in JSON format
        
    Returns:
        ValidationSummary with results and statistics
        
    Example request body:
        [
            {
                "invoice_number": "INV-001",
                "invoice_date": "2024-01-10",
                "seller_name": "ACME GmbH",
                "buyer_name": "Example AG",
                "currency": "EUR",
                "net_total": 100.00,
                "tax_amount": 19.00,
                "gross_total": 119.00
            }
        ]
    """
    try:
        # Validate the invoices
        validator = InvoiceValidator()
        summary = validator.validate_batch(invoices)
        
        return summary
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation error: {str(e)}")


@app.post("/extract-and-validate-pdfs", response_model=dict)
async def extract_and_validate_pdfs(files: List[UploadFile] = File(...)):
    """
    Extract data from PDF invoices and validate them.
    
    Args:
        files: List of PDF files to process
        
    Returns:
        Dictionary containing:
        - extracted_invoices: List of extracted Invoice objects
        - validation_summary: ValidationSummary with results
        
    Example usage with curl:
        curl -X POST "http://localhost:8000/extract-and-validate-pdfs" \\
             -F "files=@invoice1.pdf" \\
             -F "files=@invoice2.pdf"
    """
    try:
        # Create temporary directory for uploaded PDFs
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Save uploaded files
            for file in files:
                # Validate file type
                if not file.filename.lower().endswith('.pdf'):
                    raise HTTPException(
                        status_code=400, 
                        detail=f"Invalid file type: {file.filename}. Only PDF files are allowed."
                    )
                
                # Save file
                file_path = temp_path / file.filename
                with open(file_path, 'wb') as f:
                    content = await file.read()
                    f.write(content)
            
            # Extract invoices
            if USE_AI and os.getenv('OPENAI_API_KEY'):
                # Use AI extraction
                try:
                    from invoice_qc.ai_extractor import AIInvoiceExtractor
                    extractor = AIInvoiceExtractor()
                    invoices = extractor.extract_from_folder(str(temp_path), use_vision=USE_VISION)
                except Exception as e:
                    # Fallback to regex if AI fails
                    print(f"AI extraction failed, falling back to regex: {e}")
                    extractor = InvoiceExtractor()
                    invoices = extractor.extract_from_folder(str(temp_path))
            else:
                # Use regex extraction
                extractor = InvoiceExtractor()
                invoices = extractor.extract_from_folder(str(temp_path))
            
            # Validate invoices
            validator = InvoiceValidator()
            summary = validator.validate_batch(invoices)
            
            # Return both extracted data and validation results
            return {
                "extracted_invoices": [inv.model_dump(mode='json') for inv in invoices],
                "validation_summary": summary.model_dump(mode='json')
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")


@app.get("/api/info")
async def api_info():
    """
    Get API information and available endpoints.
    
    Returns:
        API metadata and endpoint descriptions
    """
    return {
        "name": "Invoice QC API",
        "version": "1.0.0",
        "description": "Invoice Extraction and Quality Control Service",
        "endpoints": {
            "/health": "Health check endpoint",
            "/validate-json": "Validate invoice JSON data (POST)",
            "/extract-and-validate-pdfs": "Extract and validate PDF invoices (POST)",
            "/api/info": "API information (GET)",
        },
        "documentation": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
