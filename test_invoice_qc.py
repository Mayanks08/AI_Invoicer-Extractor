"""
Test suite for Invoice QC system.
Run with: pytest test_invoice_qc.py
"""

import pytest
from decimal import Decimal
from datetime import date, timedelta

from invoice_qc.models import Invoice, LineItem
from invoice_qc.validator import InvoiceValidator
from invoice_qc.extractor import InvoiceExtractor


class TestInvoiceValidation:
    """Test invoice validation rules."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.validator = InvoiceValidator()
    
    def test_valid_invoice(self):
        """Test that a complete valid invoice passes validation."""
        invoice = Invoice(
            invoice_number="TEST-001",
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            seller_name="Test Seller GmbH",
            seller_tax_id="DE123456789",
            buyer_name="Test Buyer AG",
            currency="EUR",
            net_total=Decimal("100.00"),
            tax_amount=Decimal("19.00"),
            tax_rate=19.0,
            gross_total=Decimal("119.00")
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == True
        assert len(result.errors) == 0
    
    def test_missing_required_fields(self):
        """Test that missing required fields trigger errors."""
        invoice = Invoice(
            # Missing invoice_number, invoice_date, seller_name, buyer_name, currency, gross_total
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == False
        assert len(result.errors) >= 5  # Should have multiple errors
        
        error_codes = [e.error_code for e in result.errors]
        assert "MISSING_INVOICE_NUMBER" in error_codes
        assert "MISSING_INVOICE_DATE" in error_codes
        assert "MISSING_SELLER_NAME" in error_codes
        assert "MISSING_BUYER_NAME" in error_codes
    
    def test_invalid_currency(self):
        """Test that invalid currency codes are caught."""
        invoice = Invoice(
            invoice_number="TEST-002",
            invoice_date=date.today(),
            seller_name="Test Seller",
            buyer_name="Test Buyer",
            currency="INVALID",  # Invalid currency
            gross_total=Decimal("100.00")
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == False
        error_codes = [e.error_code for e in result.errors]
        assert "INVALID_CURRENCY" in error_codes
    
    def test_totals_mismatch(self):
        """Test that incorrect total calculations are detected."""
        invoice = Invoice(
            invoice_number="TEST-003",
            invoice_date=date.today(),
            seller_name="Test Seller",
            buyer_name="Test Buyer",
            currency="EUR",
            net_total=Decimal("100.00"),
            tax_amount=Decimal("19.00"),
            gross_total=Decimal("200.00")  # Incorrect! Should be 119.00
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == False
        error_codes = [e.error_code for e in result.errors]
        assert "TOTALS_MISMATCH" in error_codes
    
    def test_due_date_before_invoice_date(self):
        """Test that due date before invoice date is caught."""
        invoice = Invoice(
            invoice_number="TEST-004",
            invoice_date=date.today(),
            due_date=date.today() - timedelta(days=1),  # Before invoice date
            seller_name="Test Seller",
            buyer_name="Test Buyer",
            currency="EUR",
            gross_total=Decimal("100.00")
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == False
        error_codes = [e.error_code for e in result.errors]
        assert "DUE_DATE_BEFORE_INVOICE_DATE" in error_codes
    
    def test_negative_total(self):
        """Test that negative totals are caught."""
        invoice = Invoice(
            invoice_number="TEST-005",
            invoice_date=date.today(),
            seller_name="Test Seller",
            buyer_name="Test Buyer",
            currency="EUR",
            gross_total=Decimal("-100.00")  # Negative
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == False
        error_codes = [e.error_code for e in result.errors]
        assert "NEGATIVE_TOTAL" in error_codes
    
    def test_duplicate_detection(self):
        """Test that duplicate invoices are detected."""
        invoice1 = Invoice(
            invoice_number="DUP-001",
            invoice_date=date.today(),
            seller_name="Test Seller",
            buyer_name="Test Buyer",
            currency="EUR",
            gross_total=Decimal("100.00")
        )
        
        invoice2 = Invoice(
            invoice_number="DUP-001",  # Same number
            invoice_date=date.today(),  # Same date
            seller_name="Test Seller",  # Same seller
            buyer_name="Test Buyer",
            currency="EUR",
            gross_total=Decimal("100.00")
        )
        
        # Validate batch
        summary = self.validator.validate_batch([invoice1, invoice2])
        
        # Second invoice should have duplicate error
        assert summary.invalid_invoices >= 1
        
        # Check for duplicate error in results
        all_errors = []
        for result in summary.results:
            all_errors.extend([e.error_code for e in result.errors])
        
        assert "DUPLICATE_INVOICE" in all_errors
    
    def test_line_items_validation(self):
        """Test line item calculations are validated."""
        invoice = Invoice(
            invoice_number="TEST-006",
            invoice_date=date.today(),
            seller_name="Test Seller",
            buyer_name="Test Buyer",
            currency="EUR",
            net_total=Decimal("100.00"),
            tax_amount=Decimal("19.00"),
            gross_total=Decimal("119.00"),
            line_items=[
                LineItem(
                    description="Product A",
                    quantity=10,
                    unit_price=Decimal("5.00"),
                    line_total=Decimal("100.00")  # Wrong! Should be 50.00
                )
            ]
        )
        
        result = self.validator.validate_invoice(invoice)
        
        assert result.is_valid == False
        error_codes = [e.error_code for e in result.errors]
        assert "LINE_ITEM_CALCULATION_ERROR" in error_codes


class TestInvoiceExtraction:
    """Test invoice extraction from text."""
    
    def setup_method(self):
        """Setup test fixtures."""
        self.extractor = InvoiceExtractor()
    
    def test_extract_invoice_number(self):
        """Test invoice number extraction."""
        text = "Invoice Number: INV-12345\nDate: 2024-01-01"
        
        invoice_num = self.extractor._extract_invoice_number(text)
        
        assert invoice_num == "INV-12345"
    
    def test_extract_currency(self):
        """Test currency extraction."""
        text = "Total: 100.00 EUR"
        
        currency = self.extractor._extract_currency(text)
        
        assert currency == "EUR"
    
    def test_extract_date(self):
        """Test date extraction."""
        text = "Invoice Date: 15.01.2024"
        
        patterns = [r'Invoice\s*Date\s*:?\s*([0-9]{1,2}\.[0-9]{1,2}\.[0-9]{4})']
        invoice_date = self.extractor._extract_date(text, patterns)
        
        assert invoice_date is not None
        assert invoice_date.year == 2024
        assert invoice_date.month == 1
        assert invoice_date.day == 15


class TestBatchValidation:
    """Test batch validation functionality."""
    
    def test_batch_summary(self):
        """Test that batch summary is calculated correctly."""
        validator = InvoiceValidator()
        
        invoices = [
            # Valid invoice
            Invoice(
                invoice_number="BATCH-001",
                invoice_date=date.today(),
                seller_name="Seller 1",
                buyer_name="Buyer 1",
                currency="EUR",
                net_total=Decimal("100.00"),
                tax_amount=Decimal("19.00"),
                gross_total=Decimal("119.00")
            ),
            # Invalid invoice (missing buyer)
            Invoice(
                invoice_number="BATCH-002",
                invoice_date=date.today(),
                seller_name="Seller 2",
                # Missing buyer_name
                currency="EUR",
                gross_total=Decimal("100.00")
            ),
            # Valid invoice
            Invoice(
                invoice_number="BATCH-003",
                invoice_date=date.today(),
                seller_name="Seller 3",
                buyer_name="Buyer 3",
                currency="USD",
                gross_total=Decimal("200.00")
            )
        ]
        
        summary = validator.validate_batch(invoices)
        
        assert summary.total_invoices == 3
        assert summary.valid_invoices == 2
        assert summary.invalid_invoices == 1
        assert "MISSING_BUYER_NAME" in summary.error_counts


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
