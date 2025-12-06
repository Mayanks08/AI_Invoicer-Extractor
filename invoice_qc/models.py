"""
Invoice data models and schema definitions.
Defines the structure of extracted invoice data.
"""

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from decimal import Decimal


class LineItem(BaseModel):
    """Represents a single line item in an invoice."""
    description: Optional[str] = Field(None, description="Product or service description")
    quantity: Optional[float] = Field(None, description="Quantity of items", ge=0)
    unit_price: Optional[Decimal] = Field(None, description="Price per unit")
    line_total: Optional[Decimal] = Field(None, description="Total for this line item")
    tax_rate: Optional[float] = Field(None, description="Tax rate applied (%)")

    class Config:
        json_encoders = {
            Decimal: lambda v: float(v) if v is not None else None
        }


class Invoice(BaseModel):
    """
    Core invoice data model.
    Represents all extracted fields from an invoice PDF.
    """
    # Identifiers
    invoice_number: Optional[str] = Field(None, description="Unique invoice number")
    external_reference: Optional[str] = Field(None, description="Purchase order or reference number")
    
    # Parties
    seller_name: Optional[str] = Field(None, description="Name of the selling company")
    seller_address: Optional[str] = Field(None, description="Seller's business address")
    seller_tax_id: Optional[str] = Field(None, description="Seller's VAT/Tax ID")
    seller_registration: Optional[str] = Field(None, description="Company registration number")
    
    buyer_name: Optional[str] = Field(None, description="Name of the buying company")
    buyer_address: Optional[str] = Field(None, description="Buyer's business address")
    buyer_tax_id: Optional[str] = Field(None, description="Buyer's VAT/Tax ID")
    
    # Dates
    invoice_date: Optional[date] = Field(None, description="Date invoice was issued")
    due_date: Optional[date] = Field(None, description="Payment due date")
    delivery_date: Optional[date] = Field(None, description="Date of delivery/service")
    
    # Financial
    currency: Optional[str] = Field(None, description="Currency code (EUR, USD, etc.)")
    net_total: Optional[Decimal] = Field(None, description="Total before tax")
    tax_amount: Optional[Decimal] = Field(None, description="Total tax amount")
    tax_rate: Optional[float] = Field(None, description="Tax rate applied (%)")
    gross_total: Optional[Decimal] = Field(None, description="Total including tax")
    
    # Payment terms
    payment_terms: Optional[str] = Field(None, description="Payment terms description")
    payment_method: Optional[str] = Field(None, description="Accepted payment method")
    
    # Line items
    line_items: List[LineItem] = Field(default_factory=list, description="Individual invoice line items")
    
    # Metadata
    source_file: Optional[str] = Field(None, description="Source PDF filename")
    extraction_confidence: Optional[float] = Field(None, description="Confidence score of extraction")

    class Config:
        json_encoders = {
            Decimal: lambda v: float(v) if v is not None else None,
            date: lambda v: v.isoformat() if v is not None else None
        }


class ValidationError(BaseModel):
    """Represents a single validation error."""
    error_code: str = Field(..., description="Error code identifier")
    error_message: str = Field(..., description="Human-readable error message")
    field: Optional[str] = Field(None, description="Field that failed validation")
    severity: str = Field("error", description="Severity: error, warning, info")


class InvoiceValidationResult(BaseModel):
    """Validation result for a single invoice."""
    invoice_id: str = Field(..., description="Invoice identifier")
    is_valid: bool = Field(..., description="Whether invoice passed all validations")
    errors: List[ValidationError] = Field(default_factory=list, description="List of validation errors")
    warnings: List[ValidationError] = Field(default_factory=list, description="List of validation warnings")


class ValidationSummary(BaseModel):
    """Aggregate validation summary for a batch of invoices."""
    total_invoices: int = Field(..., description="Total number of invoices processed")
    valid_invoices: int = Field(..., description="Number of valid invoices")
    invalid_invoices: int = Field(..., description="Number of invalid invoices")
    error_counts: dict = Field(default_factory=dict, description="Count of each error type")
    warning_counts: dict = Field(default_factory=dict, description="Count of each warning type")
    results: List[InvoiceValidationResult] = Field(default_factory=list, description="Individual validation results")
