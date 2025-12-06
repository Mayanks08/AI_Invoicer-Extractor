
import os
import json
import base64
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime
from decimal import Decimal

from invoice_qc.models import Invoice, LineItem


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


class AIInvoiceExtractor:
    """
    Extract invoice data using OpenAI GPT-4o Vision.
    Provides superior extraction accuracy compared to regex-based parsing.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize AI extractor.
        
        Args:
            api_key: OpenAI API key. If None, reads from OPENAI_API_KEY env var
        """
        # Try to load from .env file
        _load_env_file()
        
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        
        if not self.api_key:
            raise ValueError(
                "OpenAI API key required. Set OPENAI_API_KEY environment variable "
                "or pass api_key parameter."
            )
        
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
        except ImportError:
            raise ImportError(
                "OpenAI package not installed. Run: pip install openai"
            )
    
    def extract_from_pdf(self, pdf_path: str, use_vision: bool = True) -> Invoice:
        """
        Extract invoice data from PDF using AI.
        
        Args:
            pdf_path: Path to PDF file
            use_vision: If True, use vision model on PDF image. If False, use text extraction
            
        Returns:
            Extracted Invoice object
        """
        if use_vision:
            return self._extract_with_vision(pdf_path)
        else:
            return self._extract_with_text(pdf_path)
    
    def _extract_with_vision(self, pdf_path: str) -> Invoice:
        """
        Extract invoice using GPT-4o Vision by converting PDF to image.
        """
        try:
            from pdf2image import convert_from_path
        except ImportError:
            raise ImportError(
                "pdf2image required for vision extraction. "
                "Run: pip install pdf2image\n"
                "Also install poppler: https://github.com/oschwartz10612/poppler-windows/releases/"
            )
        
        # Convert first page of PDF to image
        images = convert_from_path(pdf_path, first_page=1, last_page=1)
        
        if not images:
            raise ValueError(f"Could not convert PDF to image: {pdf_path}")
        
        # Convert image to base64
        import io
        img_byte_arr = io.BytesIO()
        images[0].save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()
        img_base64 = base64.b64encode(img_byte_arr).decode('utf-8')
        
        # Call GPT-4o Vision
        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": self._get_system_prompt()
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Extract all invoice data from this image. Return valid JSON only."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{img_base64}"
                            }
                        }
                    ]
                }
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=2000
        )
        
        # Parse response
        result = json.loads(response.choices[0].message.content)
        return self._parse_ai_response(result, Path(pdf_path).name)
    
    def _extract_with_text(self, pdf_path: str) -> Invoice:
        """
        Extract invoice using GPT-4o with extracted text.
        More cost-effective than vision, but may be less accurate for complex layouts.
        """
        import pdfplumber
        
        # Extract text from PDF
        with pdfplumber.open(pdf_path) as pdf:
            full_text = ""
            for page in pdf.pages:
                full_text += page.extract_text() + "\n"
        
        # Call GPT-4o
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",  # Use mini for text extraction (cheaper)
            messages=[
                {
                    "role": "system",
                    "content": self._get_system_prompt()
                },
                {
                    "role": "user",
                    "content": f"Extract all invoice data from this text:\n\n{full_text}\n\nReturn valid JSON only."
                }
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=2000
        )
        
        # Parse response
        result = json.loads(response.choices[0].message.content)
        return self._parse_ai_response(result, Path(pdf_path).name)
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for invoice extraction."""
        return """You are an expert invoice data extraction system. Extract ALL fields from the invoice.

Return a JSON object with this EXACT structure:
{
  "invoice_number": "string or null",
  "external_reference": "string or null",
  "invoice_date": "YYYY-MM-DD or null",
  "due_date": "YYYY-MM-DD or null", 
  "delivery_date": "YYYY-MM-DD or null",
  "seller_name": "string or null",
  "seller_address": "string or null",
  "seller_tax_id": "string or null",
  "seller_registration": "string or null",
  "buyer_name": "string or null",
  "buyer_address": "string or null",
  "buyer_tax_id": "string or null",
  "currency": "ISO code like EUR, USD, GBP or null",
  "net_total": "decimal number or null",
  "tax_amount": "decimal number or null",
  "tax_rate": "decimal percentage or null",
  "gross_total": "decimal number or null",
  "payment_terms": "string or null",
  "payment_method": "string or null",
  "line_items": [
    {
      "description": "string",
      "quantity": "decimal number",
      "unit_price": "decimal number or null",
      "line_total": "decimal number"
    }
  ]
}

IMPORTANT:
- Extract dates in YYYY-MM-DD format
- Use decimal numbers for all amounts (e.g., 257.04, not "257,04")
- Extract ALL line items from the invoice
- If a field is not found, use null (not empty string)
- Return ONLY valid JSON, no other text"""
    
    def _parse_ai_response(self, data: Dict[str, Any], source_file: str) -> Invoice:
        """
        Parse AI response into Invoice object.
        
        Args:
            data: JSON data from AI
            source_file: Name of source PDF file
            
        Returns:
            Invoice object
        """
        # Parse dates
        def parse_date(date_str: Optional[str]) -> Optional[datetime]:
            if not date_str:
                return None
            try:
                return datetime.fromisoformat(date_str).date()
            except (ValueError, AttributeError):
                return None
        
        # Parse decimals
        def parse_decimal(value: Any) -> Optional[Decimal]:
            if value is None:
                return None
            try:
                return Decimal(str(value))
            except Exception:
                return None
        
        # Parse line items
        line_items = []
        for item in data.get('line_items', []):
            try:
                line_items.append(LineItem(
                    description=item.get('description', ''),
                    quantity=float(item.get('quantity', 0)),
                    unit_price=parse_decimal(item.get('unit_price')),
                    line_total=parse_decimal(item.get('line_total'))
                ))
            except Exception as e:
                print(f"Warning: Could not parse line item: {e}")
                continue
        
        # Create invoice
        invoice_data = {
            'source_file': source_file,
            'invoice_number': data.get('invoice_number'),
            'external_reference': data.get('external_reference'),
            'invoice_date': parse_date(data.get('invoice_date')),
            'due_date': parse_date(data.get('due_date')),
            'delivery_date': parse_date(data.get('delivery_date')),
            'seller_name': data.get('seller_name'),
            'seller_address': data.get('seller_address'),
            'seller_tax_id': data.get('seller_tax_id'),
            'seller_registration': data.get('seller_registration'),
            'buyer_name': data.get('buyer_name'),
            'buyer_address': data.get('buyer_address'),
            'buyer_tax_id': data.get('buyer_tax_id'),
            'currency': data.get('currency'),
            'net_total': parse_decimal(data.get('net_total')),
            'tax_amount': parse_decimal(data.get('tax_amount')),
            'tax_rate': float(data.get('tax_rate')) if data.get('tax_rate') else None,
            'gross_total': parse_decimal(data.get('gross_total')),
            'payment_terms': data.get('payment_terms'),
            'payment_method': data.get('payment_method'),
            'line_items': line_items,
            'extraction_confidence': 0.95  # AI extraction is highly confident
        }
        
        return Invoice(**invoice_data)
    
    def extract_from_folder(self, pdf_dir: str, use_vision: bool = True) -> List[Invoice]:
        """
        Extract invoices from all PDFs in a directory.
        
        Args:
            pdf_dir: Path to directory containing PDF files
            use_vision: Whether to use vision model
            
        Returns:
            List of extracted Invoice objects
        """
        pdf_path = Path(pdf_dir)
        
        if not pdf_path.exists():
            raise FileNotFoundError(f"Directory not found: {pdf_dir}")
        
        # Find all PDF files (case-insensitive)
        pdf_files = list(pdf_path.glob("**/*.pdf"))
        # Remove duplicates (Windows glob is case-insensitive and may return duplicates)
        pdf_files = list(set(pdf_files))
        
        invoices = []
        for pdf_file in pdf_files:
            try:
                print(f"Processing {pdf_file.name}...")
                invoice = self.extract_from_pdf(str(pdf_file), use_vision=use_vision)
                invoices.append(invoice)
            except Exception as e:
                print(f"Error extracting {pdf_file.name}: {str(e)}")
                # Create minimal invoice with error
                invoices.append(Invoice(
                    source_file=pdf_file.name,
                    extraction_confidence=0.0
                ))
        
        return invoices


class AIValidator:
    """
    AI-powered validation that provides smart suggestions for fixing errors.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize AI validator."""
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        
        if not self.api_key:
            raise ValueError("OpenAI API key required")
        
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
        except ImportError:
            raise ImportError("OpenAI package not installed. Run: pip install openai")
    
    def suggest_fixes(self, invoice: Invoice, errors: List[Dict]) -> Dict[str, Any]:
        """
        Use AI to suggest fixes for validation errors.
        
        Args:
            invoice: Invoice with validation errors
            errors: List of validation errors
            
        Returns:
            Dictionary with suggested fixes
        """
        # Prepare error summary
        error_summary = "\n".join([
            f"- {err.get('field')}: {err.get('error_message')}"
            for err in errors
        ])
        
        # Get invoice data
        invoice_data = invoice.model_dump(mode='json')
        
        prompt = f"""Given this invoice data with validation errors, suggest fixes:

INVOICE DATA:
{json.dumps(invoice_data, indent=2, default=str)}

VALIDATION ERRORS:
{error_summary}

Provide intelligent suggestions to fix these errors. Return JSON with this structure:
{{
  "suggested_fixes": [
    {{
      "field": "field_name",
      "current_value": "current value",
      "suggested_value": "suggested value",
      "reasoning": "why this fix makes sense"
    }}
  ],
  "confidence": 0.0-1.0
}}
"""
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an invoice data correction expert."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.2
        )
        
        return json.loads(response.choices[0].message.content)
