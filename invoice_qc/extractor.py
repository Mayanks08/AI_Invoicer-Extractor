"""
PDF invoice extraction module.
Extracts structured data from invoice PDFs using text analysis and pattern matching.
"""

import re
import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime
from decimal import Decimal, InvalidOperation
import pdfplumber

from invoice_qc.models import Invoice, LineItem


class InvoiceExtractor:
    """
    Extracts structured invoice data from PDF files.
    Uses text patterns and heuristics to identify invoice fields.
    """
    
    # Common currency codes
    CURRENCIES = ['EUR', 'USD', 'GBP', 'INR', 'CHF', 'JPY', 'CNY', 'AUD', 'CAD']
    
    # Date formats to try
    DATE_FORMATS = [
        '%d.%m.%Y',  # 31.12.2024
        '%d/%m/%Y',  # 31/12/2024
        '%Y-%m-%d',  # 2024-12-31
        '%d-%m-%Y',  # 31-12-2024
        '%d %B %Y',  # 31 December 2024
        '%B %d, %Y', # December 31, 2024
    ]
    
    def __init__(self):
        """Initialize the invoice extractor."""
        self.extracted_invoices: List[Invoice] = []
    
    def extract_from_folder(self, pdf_dir: str) -> List[Invoice]:
        """
        Extract invoices from all PDFs in a directory.
        
        Args:
            pdf_dir: Path to directory containing PDF files
            
        Returns:
            List of extracted Invoice objects
        """
        pdf_path = Path(pdf_dir)
        
        if not pdf_path.exists():
            raise FileNotFoundError(f"Directory not found: {pdf_dir}")
        
        # Find all PDF files
        pdf_files = list(pdf_path.glob("*.pdf")) + list(pdf_path.glob("*.PDF"))
        
        invoices = []
        for pdf_file in pdf_files:
            try:
                invoice = self.extract_from_pdf(str(pdf_file))
                invoices.append(invoice)
            except Exception as e:
                print(f"Error extracting {pdf_file.name}: {str(e)}")
                # Create a minimal invoice object with error info
                invoices.append(Invoice(
                    source_file=pdf_file.name,
                    extraction_confidence=0.0
                ))
        
        return invoices
    
    def extract_from_pdf(self, pdf_path: str) -> Invoice:
        """
        Extract invoice data from a single PDF file.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted Invoice object
        """
        with pdfplumber.open(pdf_path) as pdf:
            # Extract text from all pages
            full_text = ""
            for page in pdf.pages:
                full_text += page.extract_text() + "\n"
        
        # Extract individual fields
        invoice_data = {
            'source_file': Path(pdf_path).name,
            'invoice_number': self._extract_invoice_number(full_text),
            'external_reference': self._extract_reference(full_text),
            'invoice_date': self._extract_invoice_date(full_text),
            'due_date': self._extract_due_date(full_text),
            'delivery_date': self._extract_delivery_date(full_text),
            'seller_name': self._extract_seller_name(full_text),
            'seller_address': self._extract_seller_address(full_text),
            'seller_tax_id': self._extract_tax_id(full_text, party='seller'),
            'seller_registration': self._extract_registration(full_text),
            'buyer_name': self._extract_buyer_name(full_text),
            'buyer_address': self._extract_buyer_address(full_text),
            'buyer_tax_id': self._extract_tax_id(full_text, party='buyer'),
            'currency': self._extract_currency(full_text),
            'net_total': self._extract_net_total(full_text),
            'tax_amount': self._extract_tax_amount(full_text),
            'tax_rate': self._extract_tax_rate(full_text),
            'gross_total': self._extract_gross_total(full_text),
            'payment_terms': self._extract_payment_terms(full_text),
            'payment_method': self._extract_payment_method(full_text),
            'line_items': self._extract_line_items(full_text),
            'extraction_confidence': self._calculate_confidence(full_text)
        }
        
        return Invoice(**invoice_data)
    
    def _extract_invoice_number(self, text: str) -> Optional[str]:
        """Extract invoice number from text."""
        patterns = [
            r'Invoice\s*(?:Number|No\.?|#)\s*:?\s*([A-Z0-9\-]+)',
            r'Invoice\s*:?\s*([A-Z0-9\-]+)',
            r'Rechnung(?:snummer)?\s*:?\s*([A-Z0-9\-]+)',
            r'Bestellung\s*(?:AUFNR)?\s*:?\s*([A-Z0-9]+)',
            r'AUFNR([A-Z0-9]+)\s*vom',
            r'Factura\s*(?:No\.?)?\s*:?\s*([A-Z0-9\-]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_reference(self, text: str) -> Optional[str]:
        """Extract external reference/PO number."""
        patterns = [
            r'(?:PO|Purchase Order|Reference|Ref\.?)\s*(?:Number|No\.?)?\s*:?\s*([A-Z0-9\-]+)',
            r'Bestellnummer\s*:?\s*([A-Z0-9\-]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_date(self, text: str, field_patterns: List[str]) -> Optional[datetime]:
        """
        Generic date extraction using multiple patterns.
        
        Args:
            text: Text to search in
            field_patterns: Regex patterns to find the date field
            
        Returns:
            Parsed datetime object or None
        """
        for pattern in field_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1).strip()
                
                # Try to parse with different date formats
                for date_format in self.DATE_FORMATS:
                    try:
                        return datetime.strptime(date_str, date_format).date()
                    except ValueError:
                        continue
        return None
    
    def _extract_invoice_date(self, text: str) -> Optional[datetime]:
        """Extract invoice date."""
        patterns = [
            r'Invoice\s*Date\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
            r'Date\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
            r'Rechnungsdatum\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
            r'Bestellung.*vom\s*([0-9]{1,2}\.[0-9]{1,2}\.[0-9]{4})',
            r'vom\s*([0-9]{1,2}\.[0-9]{1,2}\.[0-9]{4})',
            r'Fecha\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
        ]
        return self._extract_date(text, patterns)
    
    def _extract_due_date(self, text: str) -> Optional[datetime]:
        """Extract payment due date."""
        patterns = [
            r'Due\s*Date\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
            r'Payment\s*Due\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
            r'Fälligkeitsdatum\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
        ]
        return self._extract_date(text, patterns)
    
    def _extract_delivery_date(self, text: str) -> Optional[datetime]:
        """Extract delivery date."""
        patterns = [
            r'Delivery\s*Date\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
            r'Lieferdatum\s*:?\s*([0-9]{1,2}[./\-][0-9]{1,2}[./\-][0-9]{2,4})',
        ]
        return self._extract_date(text, patterns)
    
    def _extract_seller_name(self, text: str) -> Optional[str]:
        """Extract seller/vendor company name."""
        # Often the seller name appears at the top or after "From:"
        patterns = [
            r'(?:From|Seller|Vendor|Supplier)\s*:?\s*\n?\s*([A-Z][A-Za-z\s&.,]+?)(?:\n|(?=Address)|(?=VAT))',
            r'^([A-Z][A-Za-z\s&.,]+(?:GmbH|AG|Ltd|LLC|Inc|Corp|Limited))(?:\n)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.MULTILINE)
            if match:
                return match.group(1).strip()
        
        # Fallback: get first line that looks like a company name
        lines = text.split('\n')
        for line in lines[:10]:
            if re.search(r'(GmbH|AG|Ltd|LLC|Inc|Corp|Limited)', line):
                return line.strip()
        
        return None
    
    def _extract_seller_address(self, text: str) -> Optional[str]:
        """Extract seller address."""
        # Look for address patterns near seller name
        patterns = [
            r'(?:From|Seller|Vendor)\s*:?[^\n]*\n([^\n]+\n[^\n]+)',
            r'(?:Address)\s*:?\s*([^\n]+(?:\n[^\n]+)?)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_buyer_name(self, text: str) -> Optional[str]:
        """Extract buyer/customer company name."""
        patterns = [
            r'(?:To|Bill To|Customer|Buyer)\s*:?\s*\n?\s*([A-Z][A-Za-z\s&.,]+?)(?:\n|(?=Address)|(?=VAT))',
            r'Kunde\s*:?\s*([A-Za-z\s&.,]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_buyer_address(self, text: str) -> Optional[str]:
        """Extract buyer address."""
        patterns = [
            r'(?:To|Bill To|Customer)\s*:?[^\n]*\n([^\n]+\n[^\n]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_tax_id(self, text: str, party: str = 'seller') -> Optional[str]:
        """Extract VAT/Tax ID."""
        patterns = [
            r'(?:VAT|Tax ID|USt-ID|UID|BTW)\s*(?:Number|No\.?)?\s*:?\s*([A-Z]{2}[0-9A-Z]+)',
            r'(?:VAT|Tax)\s*:?\s*([A-Z]{2}[0-9]+)',
        ]
        
        # Find all matches and try to determine which is for seller/buyer
        matches = []
        for pattern in patterns:
            matches.extend(re.finditer(pattern, text, re.IGNORECASE))
        
        if matches:
            # Simple heuristic: first one is seller, second is buyer
            if party == 'seller' and len(matches) > 0:
                return matches[0].group(1).strip()
            elif party == 'buyer' and len(matches) > 1:
                return matches[1].group(1).strip()
        
        return None
    
    def _extract_registration(self, text: str) -> Optional[str]:
        """Extract company registration number."""
        patterns = [
            r'(?:Company|Registration|Reg\.?)\s*(?:Number|No\.?)?\s*:?\s*([A-Z0-9]+)',
            r'Handelsregister\s*:?\s*([A-Z0-9\s]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_currency(self, text: str) -> Optional[str]:
        """Extract currency code."""
        # Look for currency codes
        for currency in self.CURRENCIES:
            if re.search(rf'\b{currency}\b', text):
                return currency
        
        # Look for currency symbols
        if '€' in text:
            return 'EUR'
        elif '$' in text:
            return 'USD'
        elif '£' in text:
            return 'GBP'
        
        return None
    
    def _extract_amount(self, text: str, field_patterns: List[str]) -> Optional[Decimal]:
        """
        Generic amount extraction.
        
        Args:
            text: Text to search in
            field_patterns: Regex patterns to find the amount
            
        Returns:
            Decimal amount or None
        """
        for pattern in field_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount_str = match.group(1).strip()
                # Remove currency symbols and whitespace
                amount_str = re.sub(r'[€$£\s]', '', amount_str)
                
                # Handle both formats: 1,234.56 (US) and 1.234,56 (EU)
                # If comma is decimal separator (German format)
                if ',' in amount_str and '.' in amount_str:
                    # Both present: . is thousands, , is decimal
                    amount_str = amount_str.replace('.', '').replace(',', '.')
                elif ',' in amount_str:
                    # Check if it's likely decimal separator
                    parts = amount_str.split(',')
                    if len(parts) == 2 and len(parts[1]) == 2:
                        # Likely decimal: 257,04
                        amount_str = amount_str.replace(',', '.')
                    else:
                        # Likely thousands: 1,234
                        amount_str = amount_str.replace(',', '')
                
                try:
                    return Decimal(amount_str)
                except (InvalidOperation, ValueError):
                    continue
        return None
    
    def _extract_net_total(self, text: str) -> Optional[Decimal]:
        """Extract net total (subtotal before tax)."""
        patterns = [
            r'(?:Net|Subtotal|Sub-Total)\s*:?\s*[€$£]?\s*([0-9.,]+)',
            r'Netto\s*:?\s*(?:EUR)?\s*([0-9.,]+)',
            r'Gesamtwert\s*(?:EUR)?\s*([0-9.,]+)',
            r'Total\s*(?:before|excl\.?)\s*(?:Tax|VAT)\s*:?\s*(?:EUR)?\s*([0-9.,]+)',
        ]
        return self._extract_amount(text, patterns)
    
    def _extract_tax_amount(self, text: str) -> Optional[Decimal]:
        """Extract tax amount."""
        patterns = [
            r'(?:Tax|VAT|MwSt\.?)\s*(?:Amount)?\s*:?\s*[€$£]?\s*(?:EUR)?\s*([0-9.,]+)',
            r'(?:Tax|VAT)\s*\(?[0-9]+%?\)?\s*:?\s*(?:EUR)?\s*([0-9.,]+)',
            r'MwSt\.?\s*[0-9.,]+%?\s*(?:EUR)?\s*([0-9.,]+)',
        ]
        return self._extract_amount(text, patterns)
    
    def _extract_tax_rate(self, text: str) -> Optional[float]:
        """Extract tax rate percentage."""
        patterns = [
            r'(?:Tax|VAT|MwSt\.?)\s*(?:Rate)?\s*:?\s*([0-9]+(?:[.,][0-9]+)?)\s*%',
            r'([0-9]+(?:[.,][0-9]+)?)\s*%\s*(?:Tax|VAT|MwSt)',
            r'MwSt\.?\s*([0-9]+(?:,[0-9]+)?)\s*%',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    rate_str = match.group(1).replace(',', '.')
                    return float(rate_str)
                except ValueError:
                    continue
        return None
    
    def _extract_gross_total(self, text: str) -> Optional[Decimal]:
        """Extract gross total (total including tax)."""
        patterns = [
            r'(?:Total|Grand Total|Amount Due)\s*:?\s*[€$£]?\s*([0-9.,]+)',
            r'Gesamtbetrag\s*(?:inkl\.?\s*MwSt\.?)?\s*:?\s*(?:EUR)?\s*([0-9.,]+)',
            r'Gesamtwert\s*(?:inkl\.?\s*MwSt\.?)?\s*:?\s*(?:EUR)?\s*([0-9.,]+)',
            r'Total\s*(?:incl\.?|including)\s*(?:Tax|VAT|MwSt)\s*:?\s*(?:EUR)?\s*([0-9.,]+)',
            r'(?:EUR)\s*([0-9.,]+)\s*$',
        ]
        return self._extract_amount(text, patterns)
    
    def _extract_payment_terms(self, text: str) -> Optional[str]:
        """Extract payment terms."""
        patterns = [
            r'(?:Payment Terms|Terms)\s*:?\s*([^\n]+)',
            r'Zahlungsbedingungen\s*:?\s*([^\n]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_payment_method(self, text: str) -> Optional[str]:
        """Extract payment method."""
        patterns = [
            r'(?:Payment Method)\s*:?\s*([^\n]+)',
            r'(?:Bank Transfer|Wire Transfer|Credit Card|Cash|Check)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                if match.groups():
                    return match.group(1).strip()
                else:
                    return match.group(0).strip()
        return None
    
    def _extract_line_items(self, text: str) -> List[LineItem]:
        """
        Extract line items from invoice.
        This is a simplified implementation that looks for table-like structures.
        """
        line_items = []
        
        # Look for patterns like:
        # Description    Qty    Price    Total
        # Product A      10     5.00     50.00
        
        # Find section that might contain line items
        # Usually between headers like "Description" and totals
        lines = text.split('\n')
        
        in_items_section = False
        for i, line in enumerate(lines):
            # Check if this line is a header (English or German)
            if re.search(r'(?:Description|Artikelbeschreibung).*(?:Qty|Quantity|Menge).*(?:Price|Preis).*(?:Total|Gesamt|Umrechnung|Bestellwert)', line, re.IGNORECASE):
                in_items_section = True
                continue
            
            # Check for German table header
            if re.search(r'Pos\..*Artikelbeschreibung.*Preis.*Menge.*Einheit', line, re.IGNORECASE):
                in_items_section = True
                continue
            
            # Check if we've hit the totals section
            if re.search(r'(?:Subtotal|Net|Total|Tax|Gesamtwert|Gesamtbetrag)', line, re.IGNORECASE) and in_items_section:
                break
            
            if in_items_section:
                # Try to parse line item
                # Pattern: text... number number number
                item_match = re.search(
                    r'(.+?)\s+([0-9]+(?:[.,][0-9]+)?)\s+(?:VE|pro)\s+[0-9]\s+VE.*?([0-9.,]+)\s*$',
                    line
                )
                
                if not item_match:
                    item_match = re.search(
                        r'(.+?)\s+([0-9]+(?:[.,][0-9]+)?)\s+([0-9.,]+)\s+([0-9.,]+)',
                        line
                    )
                
                if item_match:
                    description = item_match.group(1).strip()
                    # Remove position numbers
                    description = re.sub(r'^[0-9]+\s+', '', description)
                    
                    if len(item_match.groups()) >= 4:
                        quantity = float(item_match.group(2).replace(',', '.'))
                        unit_price = self._parse_decimal_eu(item_match.group(3))
                        line_total = self._parse_decimal_eu(item_match.group(4))
                    else:
                        quantity = float(item_match.group(2).replace(',', '.'))
                        unit_price = None
                        line_total = self._parse_decimal_eu(item_match.group(3)) if len(item_match.groups()) >= 3 else None
                    
                    if description and line_total:
                        line_items.append(LineItem(
                            description=description,
                            quantity=quantity,
                            unit_price=unit_price,
                            line_total=line_total
                        ))
        
        return line_items
    
    def _parse_decimal(self, value: str) -> Optional[Decimal]:
        """Parse a string to Decimal, handling common formats."""
        try:
            cleaned = value.replace(',', '')
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            return None
    
    def _parse_decimal_eu(self, value: str) -> Optional[Decimal]:
        """Parse European format decimal (comma as decimal separator)."""
        try:
            # Handle formats like 16,0000 or 257,04
            cleaned = value.replace('.', '').replace(',', '.')
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            return None
    
    def _calculate_confidence(self, text: str) -> float:
        """
        Calculate extraction confidence score based on how many fields were found.
        
        Returns:
            Confidence score between 0.0 and 1.0
        """
        # Simple heuristic: count how many key terms we found
        key_terms = [
            r'Invoice',
            r'Date',
            r'Total',
            r'Tax|VAT',
            r'[A-Z]{2}[0-9]+',  # Tax ID pattern
        ]
        
        found_count = 0
        for term in key_terms:
            if re.search(term, text, re.IGNORECASE):
                found_count += 1
        
        return min(found_count / len(key_terms), 1.0)
    
    def save_to_json(self, invoices: List[Invoice], output_path: str):
        """
        Save extracted invoices to JSON file.
        
        Args:
            invoices: List of Invoice objects
            output_path: Path to output JSON file
        """
        # Convert to dictionaries
        data = [invoice.model_dump(mode='json') for invoice in invoices]
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    
    @staticmethod
    def load_from_json(json_path: str) -> List[Invoice]:
        """
        Load invoices from JSON file.
        
        Args:
            json_path: Path to JSON file
            
        Returns:
            List of Invoice objects
        """
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return [Invoice(**item) for item in data]
