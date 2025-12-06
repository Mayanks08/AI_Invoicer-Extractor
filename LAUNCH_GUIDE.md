# 🚀 Launch Guide - Invoice QC with AI

## 📋 Prerequisites

Before running the project, ensure you have:

- **Python 3.9+** installed ([Download Python](https://www.python.org/downloads/))
- **Git** (optional, for cloning) ([Download Git](https://git-scm.com/downloads))
- **OpenAI API Key** (for AI features) ([Get API Key](https://platform.openai.com/api-keys))

---

## 🔧 Installation & Setup

### Step 1: Get the Project

**Option A: Clone with Git**

```powershell
git clone <repository-url>
cd Invoicer
```

**Option B: Download ZIP**

- Download and extract the project folder
- Open PowerShell in the project directory

### Step 2: Create Virtual Environment

```powershell
# Create virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment

Create a `.env` file in the project root:

```powershell
# Create .env file
New-Item .env -ItemType File
```

Edit `.env` and add:

```env
# OpenAI API Key (required for AI features)
OPENAI_API_KEY=sk-proj-your-api-key-here

# Enable AI extraction
USE_AI_EXTRACTION=true

# AI Model (gpt-4o or gpt-4o-mini)
AI_MODEL=gpt-4o

# Vision mode (true for scanned PDFs, false for text-based - cheaper)
USE_VISION=false
```

**Get your API key from:** https://platform.openai.com/api-keys

---

## 🚀 Running the Project

### Quick Start (Automated)

```powershell
.\start.ps1
```

This will:

- ✅ Check Python installation
- ✅ Verify dependencies
- ✅ Check AI configuration
- ✅ Start the server at http://localhost:8000

### Manual Start

```powershell
# Activate environment
.\venv\Scripts\Activate.ps1

# Start server
uvicorn invoice_qc.api:app --reload
```

---

## 🌐 Access the Application

Once the server is running, open your browser and go to:

| Service          | URL                          | Description                   |
| ---------------- | ---------------------------- | ----------------------------- |
| **Web UI**       | http://localhost:8000        | Upload & validate invoices    |
| **API Docs**     | http://localhost:8000/docs   | Interactive API documentation |
| **Health Check** | http://localhost:8000/health | Status + AI configuration     |

---

## ⚙️ AI Configuration (Optional)

AI is enabled by default. To modify settings:

### Update `.env` file

```env
# Your existing API key
OPENAI_API_KEY=sk-proj-...

# Enable AI extraction
USE_AI_EXTRACTION=true

# AI Settings (optional)
AI_MODEL=gpt-4o
USE_VISION=false  # true = image mode (slower, better for scans), false = text mode (faster, cheaper)
```

### Restart the server

```powershell
# Press Ctrl+C to stop the server, then:
.\start.ps1
```

---

## 📖 How to Use the Web Interface

1. **Open Browser**: Go to http://localhost:8000
2. **Upload PDFs**: Drag and drop your invoice PDF files (any language)
3. **View Results**: See extracted data and validation results
4. **Check Extracted Data**: View invoice numbers, dates, amounts, line items
5. **Export Report**: Download JSON file with all data

---

## 🔍 Verifying Everything Works

### Check Server Health

Open: http://localhost:8000/health

You should see:

```json
{
  "status": "healthy",
  "ai_enabled": true,
  "ai_model": "gpt-4o",
  "vision_mode": false
}
```

### Test with Sample Invoice

1. Upload any invoice PDF (English, German, French, etc.)
2. Open browser console (F12 → Console tab)
3. Look for extracted data in console logs
4. Check the results table for validation details

---

## 🛠️ Troubleshooting

### Python Not Found

```powershell
# Check Python installation
python --version

# If not installed, download from: https://www.python.org/downloads/
```

### Module Not Found Errors

```powershell
# Make sure virtual environment is activated
.\venv\Scripts\Activate.ps1

# Reinstall dependencies
pip install -r requirements.txt
```

### OpenAI API Errors

1. Check `.env` file has valid API key (starts with `sk-proj-`)
2. Verify API key at: https://platform.openai.com/api-keys
3. Check you have credits: https://platform.openai.com/usage

### Port Already in Use

```powershell
# Use a different port
uvicorn invoice_qc.api:app --reload --port 8001

# Then access at: http://localhost:8001
```

### Server Won't Start

```powershell
# Check for errors
python -m uvicorn invoice_qc.api:app --reload

# Verify project structure
ls invoice_qc/
# Should show: __init__.py, api.py, models.py, extractor.py, etc.
```

---

## 📁 Project Structure

```
Invoicer/
├── venv/                   # Virtual environment (created by you)
├── invoice_qc/             # Main package
│   ├── __init__.py
│   ├── api.py             # FastAPI server
│   ├── models.py          # Data models
│   ├── extractor.py       # Regex extraction
│   ├── ai_extractor.py    # AI extraction
│   └── validator.py       # Validation rules
├── static/                 # Web UI
│   ├── index.html         # Main page
│   ├── app.js             # Frontend logic
│   └── styles.css         # Styling
├── .env                    # Configuration (you create this)
├── requirements.txt        # Dependencies
├── start.ps1              # Quick start script
└── LAUNCH_GUIDE.md        # This file
```

---

## 💡 Quick Commands Reference

```powershell
# Setup (one-time)
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Start server
.\start.ps1
# or
uvicorn invoice_qc.api:app --reload

# Stop server
# Press Ctrl+C in the terminal

# Deactivate environment
deactivate
```

---

## 📊 Understanding AI Performance

### `USE_AI_EXTRACTION`

- `true` = Use AI for PDF extraction (high accuracy)
- `false` = Use regex extraction (free, faster)

### `AI_MODEL`

- `gpt-4o` = Best accuracy ($0.01-0.02 per invoice)
- `gpt-4o-mini` = Budget option ($0.001 per invoice)

### `USE_VISION`

- `true` = Process PDF as image (best for scanned docs, requires Poppler)
- `false` = Extract text first (cheaper, faster, recommended)

---

## 🌍 Supported Languages

The AI can extract invoices in **any language**, including:

- ✅ English, German, French, Spanish, Italian
- ✅ Dutch, Portuguese, Polish, Czech
- ✅ Chinese, Japanese, Korean
- ✅ Arabic, Hebrew, Turkish
- ✅ And many more!

The AI automatically detects the language and extracts data correctly.

---

## ⚡ Performance Comparison

## ⚡ Performance Comparison

### Without AI (Regex - Free)

```
Upload PDF → Regex Extraction → Validation → Results
```

- Free
- ~60% accuracy
- Fast (0.5s per invoice)
- English invoices only

### With AI (GPT-4o - Recommended)

```
Upload PDF → AI Extraction → Validation → Results
```

- $0.004-0.015 per invoice
- ~95% accuracy
- Moderate speed (3-5s per invoice)
- **Any language supported**

---

## 💰 Cost Estimation

Based on typical invoice PDFs:

| Mode   | Model       | Cost per Invoice | Best For                    |
| ------ | ----------- | ---------------- | --------------------------- |
| Text   | gpt-4o-mini | ~$0.002          | Budget processing           |
| Text   | gpt-4o      | ~$0.004          | Best accuracy/cost ratio ⭐ |
| Vision | gpt-4o      | ~$0.015          | Scanned documents           |

**Monitor your usage:** https://platform.openai.com/usage

---

## 🎯 Next Steps

1. ✅ **Install**: Follow installation steps above
2. ✅ **Configure**: Add OpenAI API key to `.env`
3. ✅ **Start**: Run `.\start.ps1`
4. ✅ **Test**: Upload an invoice at http://localhost:8000
5. ✅ **Verify**: Check browser console (F12) for extracted data
6. ✅ **Export**: Download JSON report with full invoice data

**Need help?** Check the Troubleshooting section above.

**Happy invoice processing! 🎉**
