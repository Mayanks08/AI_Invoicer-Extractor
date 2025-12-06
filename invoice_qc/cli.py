"""
CLI interface for Invoice QC system.
Provides command-line tools for extraction, validation, and full pipeline execution.
"""

import sys
import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from invoice_qc.extractor import InvoiceExtractor
from invoice_qc.validator import InvoiceValidator
from invoice_qc.models import Invoice

# Initialize Typer app and Rich console
app = typer.Typer(help="Invoice Quality Control CLI")
console = Console()


@app.command()
def extract(
    pdf_dir: str = typer.Option(..., "--pdf-dir", help="Directory containing invoice PDFs"),
    output: str = typer.Option(..., "--output", help="Output JSON file path")
):
    """
    Extract invoice data from PDFs and save to JSON.
    
    Example:
        python -m invoice_qc.cli extract --pdf-dir ./pdfs --output invoices.json
    """
    console.print(f"\n[bold blue]Extracting invoices from:[/bold blue] {pdf_dir}")
    
    try:
        # Initialize extractor
        extractor = InvoiceExtractor()
        
        # Extract invoices
        invoices = extractor.extract_from_folder(pdf_dir)
        
        # Save to JSON
        extractor.save_to_json(invoices, output)
        
        # Display summary
        console.print(f"\n[bold green]✓ Successfully extracted {len(invoices)} invoices[/bold green]")
        console.print(f"[dim]Output saved to: {output}[/dim]\n")
        
        # Show brief preview
        _show_extraction_summary(invoices)
        
    except FileNotFoundError as e:
        console.print(f"\n[bold red]✗ Error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"\n[bold red]✗ Unexpected error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)


@app.command()
def validate(
    input: str = typer.Option(..., "--input", help="Input JSON file with extracted invoices"),
    report: str = typer.Option(..., "--report", help="Output validation report JSON file")
):
    """
    Validate extracted invoices and generate quality report.
    
    Example:
        python -m invoice_qc.cli validate --input invoices.json --report report.json
    """
    console.print(f"\n[bold blue]Validating invoices from:[/bold blue] {input}")
    
    try:
        # Load invoices from JSON
        invoices = InvoiceExtractor.load_from_json(input)
        
        # Validate
        validator = InvoiceValidator()
        summary = validator.validate_batch(invoices)
        
        # Save report
        with open(report, 'w', encoding='utf-8') as f:
            json.dump(summary.model_dump(mode='json'), f, indent=2, default=str)
        
        # Display summary
        console.print(f"\n[bold green]✓ Validation complete[/bold green]")
        console.print(f"[dim]Report saved to: {report}[/dim]\n")
        
        _show_validation_summary(summary)
        
        # Exit with error code if there are invalid invoices
        if summary.invalid_invoices > 0:
            raise typer.Exit(code=1)
        
    except FileNotFoundError as e:
        console.print(f"\n[bold red]✗ Error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"\n[bold red]✗ Unexpected error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)


@app.command()
def full_run(
    pdf_dir: str = typer.Option(..., "--pdf-dir", help="Directory containing invoice PDFs"),
    report: str = typer.Option(..., "--report", help="Output validation report JSON file"),
    save_extracted: Optional[str] = typer.Option(None, "--save-extracted", 
                                                   help="Optionally save extracted data to JSON")
):
    """
    Extract invoices from PDFs and validate them in one step.
    
    Example:
        python -m invoice_qc.cli full-run --pdf-dir ./pdfs --report report.json
    """
    console.print(Panel.fit(
        "[bold]Invoice QC Full Pipeline[/bold]\n"
        "Extract → Validate → Report",
        border_style="blue"
    ))
    
    try:
        # Step 1: Extract
        console.print("\n[bold cyan]Step 1/2:[/bold cyan] Extracting invoices...")
        extractor = InvoiceExtractor()
        invoices = extractor.extract_from_folder(pdf_dir)
        console.print(f"[green]✓ Extracted {len(invoices)} invoices[/green]")
        
        # Optionally save extracted data
        if save_extracted:
            extractor.save_to_json(invoices, save_extracted)
            console.print(f"[dim]Saved to: {save_extracted}[/dim]")
        
        # Step 2: Validate
        console.print("\n[bold cyan]Step 2/2:[/bold cyan] Validating invoices...")
        validator = InvoiceValidator()
        summary = validator.validate_batch(invoices)
        console.print(f"[green]✓ Validation complete[/green]")
        
        # Save report
        with open(report, 'w', encoding='utf-8') as f:
            json.dump(summary.model_dump(mode='json'), f, indent=2, default=str)
        console.print(f"[dim]Report saved to: {report}[/dim]")
        
        # Display results
        console.print("\n" + "="*60)
        _show_validation_summary(summary)
        
        # Exit with error code if there are invalid invoices
        if summary.invalid_invoices > 0:
            console.print("\n[bold yellow]⚠ Some invoices failed validation[/bold yellow]\n")
            raise typer.Exit(code=1)
        else:
            console.print("\n[bold green]✓ All invoices passed validation![/bold green]\n")
        
    except FileNotFoundError as e:
        console.print(f"\n[bold red]✗ Error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"\n[bold red]✗ Unexpected error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)


def _show_extraction_summary(invoices: list):
    """Display a summary table of extracted invoices."""
    table = Table(title="Extracted Invoices", box=box.ROUNDED)
    
    table.add_column("Invoice #", style="cyan")
    table.add_column("Date", style="magenta")
    table.add_column("Seller", style="green")
    table.add_column("Buyer", style="blue")
    table.add_column("Total", style="yellow", justify="right")
    
    for inv in invoices[:10]:  # Show first 10
        table.add_row(
            inv.invoice_number or "N/A",
            str(inv.invoice_date) if inv.invoice_date else "N/A",
            (inv.seller_name[:30] + "...") if inv.seller_name and len(inv.seller_name) > 30 
                else (inv.seller_name or "N/A"),
            (inv.buyer_name[:30] + "...") if inv.buyer_name and len(inv.buyer_name) > 30 
                else (inv.buyer_name or "N/A"),
            f"{inv.gross_total or 0:.2f} {inv.currency or ''}"
        )
    
    if len(invoices) > 10:
        table.add_row("...", "...", "...", "...", f"(+{len(invoices) - 10} more)")
    
    console.print(table)


def _show_validation_summary(summary):
    """Display validation summary in a formatted table."""
    # Summary stats
    stats_table = Table(title="Validation Summary", box=box.DOUBLE)
    stats_table.add_column("Metric", style="bold")
    stats_table.add_column("Count", justify="right", style="cyan")
    stats_table.add_column("Percentage", justify="right", style="magenta")
    
    valid_pct = (summary.valid_invoices / summary.total_invoices * 100) if summary.total_invoices > 0 else 0
    invalid_pct = (summary.invalid_invoices / summary.total_invoices * 100) if summary.total_invoices > 0 else 0
    
    stats_table.add_row("Total Invoices", str(summary.total_invoices), "100%")
    stats_table.add_row(
        "✓ Valid", 
        str(summary.valid_invoices), 
        f"{valid_pct:.1f}%",
        style="green"
    )
    stats_table.add_row(
        "✗ Invalid", 
        str(summary.invalid_invoices), 
        f"{invalid_pct:.1f}%",
        style="red" if summary.invalid_invoices > 0 else "dim"
    )
    
    console.print(stats_table)
    
    # Error breakdown
    if summary.error_counts:
        console.print("\n[bold red]Top Errors:[/bold red]")
        error_table = Table(box=box.SIMPLE)
        error_table.add_column("Error Code", style="red")
        error_table.add_column("Count", justify="right", style="yellow")
        
        # Sort by count and show top 10
        sorted_errors = sorted(summary.error_counts.items(), key=lambda x: x[1], reverse=True)
        for error_code, count in sorted_errors[:10]:
            error_table.add_row(error_code, str(count))
        
        console.print(error_table)
    
    # Warning breakdown
    if summary.warning_counts:
        console.print("\n[bold yellow]Warnings:[/bold yellow]")
        warning_table = Table(box=box.SIMPLE)
        warning_table.add_column("Warning Code", style="yellow")
        warning_table.add_column("Count", justify="right", style="cyan")
        
        sorted_warnings = sorted(summary.warning_counts.items(), key=lambda x: x[1], reverse=True)
        for warning_code, count in sorted_warnings[:10]:
            warning_table.add_row(warning_code, str(count))
        
        console.print(warning_table)


@app.command(name="ai-extract")
def ai_extract(
    pdf_dir: str = typer.Option(..., "--pdf-dir", help="Directory containing invoice PDFs"),
    output: str = typer.Option(..., "--output", help="Output JSON file path"),
    api_key: Optional[str] = typer.Option(None, "--api-key", help="OpenAI API key (or set OPENAI_API_KEY env var)"),
    use_vision: bool = typer.Option(True, "--vision/--no-vision", help="Use GPT-4o Vision (more accurate but slower)"),
    model: str = typer.Option("gpt-4o", "--model", help="Model to use: gpt-4o or gpt-4o-mini")
):
    """
    Extract invoice data using AI (OpenAI GPT-4o/GPT-4o-mini).
    
    This provides significantly better accuracy than regex-based extraction,
    especially for non-standard or international invoice formats.
    
    Example:
        python -m invoice_qc.cli ai-extract --pdf-dir ./pdfs --output invoices.json
        python -m invoice_qc.cli ai-extract --pdf-dir ./pdfs --output invoices.json --no-vision
    """
    console.print(f"\n[bold blue]🤖 AI-Powered Extraction[/bold blue]")
    console.print(f"[dim]Model: {model} {'(Vision)' if use_vision else '(Text)'}[/dim]\n")
    
    try:
        from invoice_qc.ai_extractor import AIInvoiceExtractor
        
        # Initialize AI extractor
        extractor = AIInvoiceExtractor(api_key=api_key)
        
        # Extract invoices
        console.print(f"[yellow]Processing PDFs from: {pdf_dir}[/yellow]")
        invoices = extractor.extract_from_folder(pdf_dir, use_vision=use_vision)
        
        # Save to JSON
        import json
        data = [invoice.model_dump(mode='json') for invoice in invoices]
        with open(output, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        
        # Display summary
        console.print(f"\n[bold green]✓ Successfully extracted {len(invoices)} invoices with AI[/bold green]")
        console.print(f"[dim]Output saved to: {output}[/dim]\n")
        
        _show_extraction_summary(invoices)
        
    except ImportError as e:
        console.print(f"\n[bold red]✗ Missing dependency:[/bold red] {e}\n", style="red")
        console.print("[yellow]Install AI dependencies:[/yellow]")
        console.print("  pip install openai pdf2image\n")
        raise typer.Exit(code=1)
    except ValueError as e:
        console.print(f"\n[bold red]✗ Configuration error:[/bold red] {e}\n", style="red")
        console.print("[yellow]Set your OpenAI API key:[/yellow]")
        console.print("  export OPENAI_API_KEY='your-key-here'  # Linux/Mac")
        console.print("  set OPENAI_API_KEY=your-key-here       # Windows\n")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"\n[bold red]✗ Error:[/bold red] {e}\n", style="red")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
