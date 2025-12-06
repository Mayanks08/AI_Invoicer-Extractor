"""
Invoice validation module.
Validates extracted invoice data against business rules and schema constraints.
"""

from typing import List, Dict, Set
from datetime import date, timedelta
from decimal import Decimal
from collections import defaultdict

from invoice_qc.models import (
    Invoice, 
    InvoiceValidationResult, 
    ValidationError, 
    ValidationSummary
)


class InvoiceValidator:
    """
    Validates invoice data against business rules.
    Implements completeness, format, business logic, and anomaly detection rules.
    """
    
    # Known currency codes
    VALID_CURRENCIES = {'EUR', 'USD', 'GBP', 'INR', 'CHF', 'JPY', 'CNY', 'AUD', 'CAD'}
    
    # Tolerance for decimal comparisons (to handle floating point precision)
    DECIMAL_TOLERANCE = Decimal('0.01')
    
    def __init__(self):
        """Initialize the validator."""
        self.seen_invoices: Set[str] = set()
    
    def validate_batch(self, invoices: List[Invoice]) -> ValidationSummary:
        """
        Validate a batch of invoices and generate summary.
        
        Args:
            invoices: List of Invoice objects to validate
            
        Returns:
            ValidationSummary with results and statistics
        """
        results = []
        error_counts = defaultdict(int)
        warning_counts = defaultdict(int)
        
        # Reset duplicate tracking for this batch
        self.seen_invoices = set()
        
        for invoice in invoices:
            result = self.validate_invoice(invoice)
            results.append(result)
            
            # Count errors and warnings
            for error in result.errors:
                error_counts[error.error_code] += 1
            for warning in result.warnings:
                warning_counts[warning.error_code] += 1
        
        # Calculate summary statistics
        valid_count = sum(1 for r in results if r.is_valid)
        
        return ValidationSummary(
            total_invoices=len(invoices),
            valid_invoices=valid_count,
            invalid_invoices=len(invoices) - valid_count,
            error_counts=dict(error_counts),
            warning_counts=dict(warning_counts),
            results=results
        )
    
    def validate_invoice(self, invoice: Invoice) -> InvoiceValidationResult:
        """
        Validate a single invoice against all rules.
        
        Args:
            invoice: Invoice object to validate
            
        Returns:
            InvoiceValidationResult with errors and validity status
        """
        errors = []
        warnings = []
        
        # 1. COMPLETENESS RULES
        errors.extend(self._check_completeness(invoice))
        
        # 2. FORMAT/TYPE RULES
        errors.extend(self._check_formats(invoice))
        
        # 3. BUSINESS LOGIC RULES
        errors.extend(self._check_business_rules(invoice))
        
        # 4. ANOMALY/DUPLICATE RULES
        errors.extend(self._check_anomalies(invoice))
        warnings.extend(self._check_warnings(invoice))
        
        # Determine invoice ID for result
        invoice_id = invoice.invoice_number or invoice.source_file or "UNKNOWN"
        
        return InvoiceValidationResult(
            invoice_id=invoice_id,
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _check_completeness(self, invoice: Invoice) -> List[ValidationError]:
        """
        COMPLETENESS RULES:
        Ensure required fields are present and non-empty.
        
        Rationale: Core invoice fields must be present for proper processing
        and accounting compliance.
        """
        errors = []
        
        # Rule 1: Invoice number must be present
        if not invoice.invoice_number or invoice.invoice_number.strip() == "":
            errors.append(ValidationError(
                error_code="MISSING_INVOICE_NUMBER",
                error_message="Invoice number is required and cannot be empty",
                field="invoice_number",
                severity="error"
            ))
        
        # Rule 2: Invoice date must be present
        if not invoice.invoice_date:
            errors.append(ValidationError(
                error_code="MISSING_INVOICE_DATE",
                error_message="Invoice date is required",
                field="invoice_date",
                severity="error"
            ))
        
        # Rule 3: Seller name must be present
        if not invoice.seller_name or invoice.seller_name.strip() == "":
            errors.append(ValidationError(
                error_code="MISSING_SELLER_NAME",
                error_message="Seller name is required and cannot be empty",
                field="seller_name",
                severity="error"
            ))
        
        # Rule 4: Buyer name must be present
        if not invoice.buyer_name or invoice.buyer_name.strip() == "":
            errors.append(ValidationError(
                error_code="MISSING_BUYER_NAME",
                error_message="Buyer name is required and cannot be empty",
                field="buyer_name",
                severity="error"
            ))
        
        # Rule 5: Currency must be specified
        if not invoice.currency:
            errors.append(ValidationError(
                error_code="MISSING_CURRENCY",
                error_message="Currency code is required",
                field="currency",
                severity="error"
            ))
        
        # Rule 6: Gross total must be present
        if invoice.gross_total is None:
            errors.append(ValidationError(
                error_code="MISSING_GROSS_TOTAL",
                error_message="Gross total amount is required",
                field="gross_total",
                severity="error"
            ))
        
        return errors
    
    def _check_formats(self, invoice: Invoice) -> List[ValidationError]:
        """
        FORMAT/TYPE RULES:
        Validate data formats and types.
        
        Rationale: Data must be in correct format for processing, integration,
        and to prevent system errors.
        """
        errors = []
        
        # Rule 1: Currency must be a known code
        if invoice.currency and invoice.currency not in self.VALID_CURRENCIES:
            errors.append(ValidationError(
                error_code="INVALID_CURRENCY",
                error_message=f"Currency '{invoice.currency}' is not a recognized currency code",
                field="currency",
                severity="error"
            ))
        
        # Rule 2: Invoice date must be reasonable (not too far in past/future)
        if invoice.invoice_date:
            # Check if date is within last 10 years or up to 1 year in future
            min_date = date.today() - timedelta(days=3650)  # 10 years ago
            max_date = date.today() + timedelta(days=365)   # 1 year ahead
            
            if invoice.invoice_date < min_date:
                errors.append(ValidationError(
                    error_code="INVALID_INVOICE_DATE_TOO_OLD",
                    error_message=f"Invoice date {invoice.invoice_date} is too far in the past",
                    field="invoice_date",
                    severity="error"
                ))
            elif invoice.invoice_date > max_date:
                errors.append(ValidationError(
                    error_code="INVALID_INVOICE_DATE_FUTURE",
                    error_message=f"Invoice date {invoice.invoice_date} is too far in the future",
                    field="invoice_date",
                    severity="error"
                ))
        
        # Rule 3: Tax ID format validation (basic check for structure)
        if invoice.seller_tax_id:
            # Should start with 2 letters followed by alphanumeric
            if not self._is_valid_tax_id_format(invoice.seller_tax_id):
                errors.append(ValidationError(
                    error_code="INVALID_TAX_ID_FORMAT",
                    error_message=f"Seller tax ID '{invoice.seller_tax_id}' has invalid format",
                    field="seller_tax_id",
                    severity="error"
                ))
        
        return errors
    
    def _check_business_rules(self, invoice: Invoice) -> List[ValidationError]:
        """
        BUSINESS LOGIC RULES:
        Validate business logic and calculations.
        
        Rationale: Ensures invoice calculations are correct and data is
        logically consistent for accounting and payment processing.
        """
        errors = []
        
        # Rule 1: Due date must be on or after invoice date
        if invoice.invoice_date and invoice.due_date:
            if invoice.due_date < invoice.invoice_date:
                errors.append(ValidationError(
                    error_code="DUE_DATE_BEFORE_INVOICE_DATE",
                    error_message=f"Due date {invoice.due_date} is before invoice date {invoice.invoice_date}",
                    field="due_date",
                    severity="error"
                ))
        
        # Rule 2: Net total + tax amount ≈ gross total
        if all([invoice.net_total is not None, 
                invoice.tax_amount is not None, 
                invoice.gross_total is not None]):
            
            calculated_total = invoice.net_total + invoice.tax_amount
            difference = abs(calculated_total - invoice.gross_total)
            
            if difference > self.DECIMAL_TOLERANCE:
                errors.append(ValidationError(
                    error_code="TOTALS_MISMATCH",
                    error_message=f"Net ({invoice.net_total}) + Tax ({invoice.tax_amount}) "
                                 f"≠ Gross ({invoice.gross_total}). Difference: {difference}",
                    field="gross_total",
                    severity="error"
                ))
        
        # Rule 3: Sum of line item totals ≈ net total (if line items exist)
        if invoice.line_items and invoice.net_total is not None:
            line_items_sum = sum(
                (item.line_total or Decimal(0)) 
                for item in invoice.line_items
            )
            
            difference = abs(line_items_sum - invoice.net_total)
            
            if difference > self.DECIMAL_TOLERANCE:
                errors.append(ValidationError(
                    error_code="LINE_ITEMS_TOTAL_MISMATCH",
                    error_message=f"Sum of line items ({line_items_sum}) "
                                 f"≠ Net total ({invoice.net_total}). Difference: {difference}",
                    field="net_total",
                    severity="error"
                ))
        
        # Rule 4: Tax calculation check (if tax rate is provided)
        if all([invoice.net_total is not None,
                invoice.tax_amount is not None,
                invoice.tax_rate is not None]):
            
            expected_tax = invoice.net_total * Decimal(str(invoice.tax_rate / 100))
            difference = abs(expected_tax - invoice.tax_amount)
            
            if difference > self.DECIMAL_TOLERANCE:
                errors.append(ValidationError(
                    error_code="TAX_CALCULATION_MISMATCH",
                    error_message=f"Tax amount ({invoice.tax_amount}) does not match "
                                 f"expected tax ({expected_tax}) based on rate {invoice.tax_rate}%",
                    field="tax_amount",
                    severity="error"
                ))
        
        # Rule 5: Line item quantity × unit price ≈ line total
        for idx, item in enumerate(invoice.line_items):
            if all([item.quantity is not None,
                    item.unit_price is not None,
                    item.line_total is not None]):
                
                expected_total = Decimal(str(item.quantity)) * item.unit_price
                difference = abs(expected_total - item.line_total)
                
                if difference > self.DECIMAL_TOLERANCE:
                    errors.append(ValidationError(
                        error_code="LINE_ITEM_CALCULATION_ERROR",
                        error_message=f"Line item {idx + 1}: Qty ({item.quantity}) × "
                                     f"Price ({item.unit_price}) ≠ Total ({item.line_total})",
                        field=f"line_items[{idx}].line_total",
                        severity="error"
                    ))
        
        return errors
    
    def _check_anomalies(self, invoice: Invoice) -> List[ValidationError]:
        """
        ANOMALY/DUPLICATE RULES:
        Detect unusual patterns and duplicates.
        
        Rationale: Prevent duplicate processing and catch data quality issues
        that could indicate errors or fraud.
        """
        errors = []
        
        # Rule 1: Totals should not be negative
        if invoice.gross_total is not None and invoice.gross_total < 0:
            errors.append(ValidationError(
                error_code="NEGATIVE_TOTAL",
                error_message=f"Gross total cannot be negative: {invoice.gross_total}",
                field="gross_total",
                severity="error"
            ))
        
        if invoice.net_total is not None and invoice.net_total < 0:
            errors.append(ValidationError(
                error_code="NEGATIVE_NET_TOTAL",
                error_message=f"Net total cannot be negative: {invoice.net_total}",
                field="net_total",
                severity="error"
            ))
        
        # Rule 2: Duplicate invoice detection
        # Create a unique key from invoice number + seller + date
        if invoice.invoice_number and invoice.seller_name and invoice.invoice_date:
            invoice_key = f"{invoice.invoice_number}|{invoice.seller_name}|{invoice.invoice_date}"
            
            if invoice_key in self.seen_invoices:
                errors.append(ValidationError(
                    error_code="DUPLICATE_INVOICE",
                    error_message=f"Duplicate invoice detected: {invoice.invoice_number} "
                                 f"from {invoice.seller_name} on {invoice.invoice_date}",
                    field="invoice_number",
                    severity="error"
                ))
            else:
                self.seen_invoices.add(invoice_key)
        
        # Rule 3: Zero amount invoices
        if invoice.gross_total is not None and invoice.gross_total == 0:
            errors.append(ValidationError(
                error_code="ZERO_AMOUNT_INVOICE",
                error_message="Invoice has zero gross total",
                field="gross_total",
                severity="error"
            ))
        
        return errors
    
    def _check_warnings(self, invoice: Invoice) -> List[ValidationError]:
        """
        WARNING CHECKS:
        Non-critical issues that should be reviewed but don't invalidate the invoice.
        
        Rationale: Surface potential issues for manual review without blocking processing.
        """
        warnings = []
        
        # Warning 1: Missing optional but recommended fields
        if not invoice.seller_tax_id:
            warnings.append(ValidationError(
                error_code="MISSING_SELLER_TAX_ID",
                error_message="Seller tax ID is recommended for compliance",
                field="seller_tax_id",
                severity="warning"
            ))
        
        if not invoice.due_date:
            warnings.append(ValidationError(
                error_code="MISSING_DUE_DATE",
                error_message="Due date is recommended for payment tracking",
                field="due_date",
                severity="warning"
            ))
        
        # Warning 2: Low extraction confidence
        if invoice.extraction_confidence is not None and invoice.extraction_confidence < 0.5:
            warnings.append(ValidationError(
                error_code="LOW_EXTRACTION_CONFIDENCE",
                error_message=f"Low extraction confidence: {invoice.extraction_confidence:.2%}",
                field="extraction_confidence",
                severity="warning"
            ))
        
        # Warning 3: Missing line items
        if not invoice.line_items or len(invoice.line_items) == 0:
            warnings.append(ValidationError(
                error_code="NO_LINE_ITEMS",
                error_message="No line items extracted - invoice may not be fully parsed",
                field="line_items",
                severity="warning"
            ))
        
        # Warning 4: Very short payment terms (less than 7 days)
        if invoice.invoice_date and invoice.due_date:
            days_to_pay = (invoice.due_date - invoice.invoice_date).days
            if days_to_pay < 7:
                warnings.append(ValidationError(
                    error_code="SHORT_PAYMENT_TERMS",
                    error_message=f"Payment terms are very short: {days_to_pay} days",
                    field="due_date",
                    severity="warning"
                ))
        
        return warnings
    
    def _is_valid_tax_id_format(self, tax_id: str) -> bool:
        """
        Validate tax ID format (simplified).
        Real implementation would check country-specific formats.
        
        Args:
            tax_id: Tax ID string
            
        Returns:
            True if format is valid
        """
        # Basic check: 2 letters followed by alphanumeric characters
        import re
        return bool(re.match(r'^[A-Z]{2}[A-Z0-9]+$', tax_id.replace(' ', '').replace('-', '')))
