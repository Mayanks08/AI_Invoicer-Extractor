# Invoice QC Service Startup Script
# Starts the FastAPI server for the Invoice Quality Control system

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Invoice QC Service Starting..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if Python is installed
try {
    $pythonVersion = python --version 2>&1
    Write-Host "✓ Python found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "✗ Python not found. Please install Python 3.8+" -ForegroundColor Red
    exit 1
}

# Check if dependencies are installed
Write-Host ""
Write-Host "Checking dependencies..." -ForegroundColor Yellow

$checkImport = python -c "import fastapi, pdfplumber, typer, rich" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Dependencies not installed" -ForegroundColor Red
    Write-Host ""
    $install = Read-Host "Would you like to install dependencies now? (y/n)"
    
    if ($install -eq 'y' -or $install -eq 'Y') {
        Write-Host ""
        Write-Host "Installing dependencies..." -ForegroundColor Yellow
        pip install -r requirements.txt
        
        if ($LASTEXITCODE -ne 0) {
            Write-Host "✗ Failed to install dependencies" -ForegroundColor Red
            exit 1
        }
    } else {
        Write-Host "Please run: pip install -r requirements.txt" -ForegroundColor Yellow
        exit 1
    }
}

Write-Host "✓ All dependencies installed" -ForegroundColor Green

# Check AI configuration
Write-Host ""
if (Test-Path .env) {
    Write-Host "✓ Configuration file (.env) found" -ForegroundColor Green
    $envContent = Get-Content .env -Raw
    
    if ($envContent -match 'OPENAI_API_KEY=sk-') {
        Write-Host "✓ OpenAI API key configured" -ForegroundColor Green
        
        if ($envContent -match 'USE_AI_EXTRACTION=true') {
            Write-Host "🤖 AI-powered extraction: ENABLED" -ForegroundColor Magenta
        } else {
            Write-Host "📝 AI-powered extraction: Available (set USE_AI_EXTRACTION=true to enable)" -ForegroundColor Yellow
        }
    } else {
        Write-Host "📝 AI features: Not configured (regex extraction will be used)" -ForegroundColor Yellow
    }
} else {
    Write-Host "📝 No .env file (using default regex extraction)" -ForegroundColor Yellow
}

# Start the server
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Starting FastAPI Server..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Server will be available at:" -ForegroundColor Green
Write-Host "  • Web UI:     http://localhost:8000" -ForegroundColor White
Write-Host "  • API Docs:   http://localhost:8000/docs" -ForegroundColor White
Write-Host "  • Health:     http://localhost:8000/health" -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

# Start uvicorn
uvicorn invoice_qc.api:app --reload --host 0.0.0.0 --port 8000
