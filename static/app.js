/**
 * Invoice QC Console - Frontend Application
 * Handles file uploads, JSON validation, and results display
 */

// Global state
let currentResults = null;
let currentInvoices = []; // Store extracted invoice data

// Initialize application
document.addEventListener('DOMContentLoaded', () => {
    initializeFileUpload();
    initializeButtons();
    initializeFilters();
});


function initializeFileUpload() {
    const uploadArea = document.getElementById('upload-area');
    const fileInput = document.getElementById('pdf-files');
    const fileList = document.getElementById('file-list');
    const processBtn = document.getElementById('process-pdfs-btn');
    
    let selectedFiles = [];
    
    // Click to upload
    uploadArea.addEventListener('click', (e) => {
        if (e.target.closest('.file-item')) return;
        fileInput.click();
    });
    
    // File selection
    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });
    
    // Drag and drop
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('drag-over');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('drag-over');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('drag-over');
        handleFiles(e.dataTransfer.files);
    });
    
    /**
     * Handle selected files
     */
    function handleFiles(files) {
        // Filter PDF files only
        const pdfFiles = Array.from(files).filter(f => 
            f.name.toLowerCase().endsWith('.pdf')
        );
        
        if (pdfFiles.length === 0) {
            alert('Please select PDF files only');
            return;
        }
        
        selectedFiles = pdfFiles;
        displayFileList();
        processBtn.disabled = false;
    }
    
    
    function displayFileList() {
        if (selectedFiles.length === 0) {
            fileList.innerHTML = '';
            processBtn.disabled = true;
            return;
        }
        
        fileList.innerHTML = selectedFiles.map((file, index) => `
            <div class="file-item">
                <span>📄 ${file.name} (${formatFileSize(file.size)})</span>
                <button onclick="removeFile(${index})">Remove</button>
            </div>
        `).join('');
    }
    
    /**
     * Remove file from selection
     */
    window.removeFile = (index) => {
        selectedFiles.splice(index, 1);
        displayFileList();
    };
    
    /**
     * Get selected files for processing
     */
    window.getSelectedFiles = () => selectedFiles;
}

/**
 * Initialize button event handlers
 */
function initializeButtons() {
    // Process PDFs button
    document.getElementById('process-pdfs-btn').addEventListener('click', async () => {
        const files = window.getSelectedFiles();
        if (files.length === 0) {
            alert('Please select PDF files first');
            return;
        }
        
        await processPDFs(files);
    });
    
    // Export button
    document.getElementById('export-btn').addEventListener('click', () => {
        exportResults();
    });
}

/**
 * Initialize filter controls
 */
function initializeFilters() {
    document.getElementById('filter-invalid').addEventListener('change', (e) => {
        if (currentResults) {
            displayResults(currentResults, e.target.checked);
        }
    });
}

/**
 * Process PDF files via API
 */
async function processPDFs(files) {
    showLoading(true);
    hideResults();
    
    try {
        console.log('=== UPLOADING FILES ===');
        console.log('Number of files selected:', files.length);
        console.log('File names:', files.map(f => f.name));
        console.log('====================');
        
        const formData = new FormData();
        files.forEach(file => {
            formData.append('files', file);
        });
        
        const response = await fetch('/extract-and-validate-pdfs', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Processing failed');
        }
        
        const result = await response.json();
        
        // ===== DEBUGGING: Print API response =====
        console.log('=== API RESPONSE ===');
        console.log('Full Response:', result);
        console.log('Validation Summary:', result.validation_summary);
        console.log('Extracted Invoices:', result.extracted_invoices);
        console.log('Number of invoices:', result.extracted_invoices?.length || 0);
        
        if (result.extracted_invoices && result.extracted_invoices.length > 0) {
            console.log('=== FIRST INVOICE DETAILS ===');
            console.log('Invoice Number:', result.extracted_invoices[0].invoice_number);
            console.log('Invoice Date:', result.extracted_invoices[0].invoice_date);
            console.log('Seller:', result.extracted_invoices[0].seller_name);
            console.log('Buyer:', result.extracted_invoices[0].buyer_name);
            console.log('Currency:', result.extracted_invoices[0].currency);
            console.log('Gross Total:', result.extracted_invoices[0].gross_total);
            console.log('Net Total:', result.extracted_invoices[0].net_total);
            console.log('Tax Amount:', result.extracted_invoices[0].tax_amount);
            console.log('Tax Rate:', result.extracted_invoices[0].tax_rate);
            console.log('Line Items:', result.extracted_invoices[0].line_items);
        }
        console.log('====================');
        
        currentResults = result.validation_summary;
        currentInvoices = result.extracted_invoices || []; // Store extracted invoice data
        
        displaySummary(result.validation_summary);
        displayResults(result.validation_summary, document.getElementById('filter-invalid').checked);
        
    } catch (error) {
        alert(`Error: ${error.message}`);
        console.error('Processing error:', error);
    } finally {
        showLoading(false);
    }
}

/**
 * Validate JSON data via API
 */
async function validateJSON(jsonString) {
    showLoading(true);
    hideResults();
    
    try {
        // Parse JSON
        let invoices;
        try {
            invoices = JSON.parse(jsonString);
        } catch (e) {
            throw new Error('Invalid JSON format: ' + e.message);
        }
        
        // Ensure it's an array
        if (!Array.isArray(invoices)) {
            invoices = [invoices];
        }
        
        // Call API
        const response = await fetch('/validate-json', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(invoices)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Validation failed');
        }
        
        const result = await response.json();
        currentResults = result;
        
        displaySummary(result);
        displayResults(result, document.getElementById('filter-invalid').checked);
        
    } catch (error) {
        alert(`Error: ${error.message}`);
        console.error('Validation error:', error);
    } finally {
        showLoading(false);
    }
}

/**
 * Display validation summary statistics
 */
function displaySummary(summary) {
    document.getElementById('total-count').textContent = summary.total_invoices;
    document.getElementById('valid-count').textContent = summary.valid_invoices;
    document.getElementById('invalid-count').textContent = summary.invalid_invoices;
    
    const successRate = summary.total_invoices > 0 
        ? ((summary.valid_invoices / summary.total_invoices) * 100).toFixed(1)
        : 0;
    document.getElementById('success-rate').textContent = `${successRate}%`;
    
    // Display error breakdown if there are errors
    if (Object.keys(summary.error_counts || {}).length > 0) {
        displayErrorBreakdown(summary.error_counts, summary.warning_counts || {});
        document.getElementById('error-breakdown').style.display = 'block';
    } else {
        document.getElementById('error-breakdown').style.display = 'none';
    }
    
    document.getElementById('summary-section').style.display = 'block';
}

/**
 * Display error breakdown chart
 */
function displayErrorBreakdown(errorCounts, warningCounts) {
    const errorList = document.getElementById('error-list');
    
    // Combine errors and warnings
    const allIssues = [];
    
    Object.entries(errorCounts).forEach(([code, count]) => {
        allIssues.push({ code, count, type: 'error' });
    });
    
    Object.entries(warningCounts).forEach(([code, count]) => {
        allIssues.push({ code, count, type: 'warning' });
    });
    
    // Sort by count
    allIssues.sort((a, b) => b.count - a.count);
    
    // Display top 10
    errorList.innerHTML = allIssues.slice(0, 10).map(issue => `
        <div class="error-item ${issue.type}">
            <span class="error-code">${formatErrorCode(issue.code)}</span>
            <span class="error-count">${issue.count}</span>
        </div>
    `).join('');
}

/**
 * Display validation results table
 */
function displayResults(summary, showInvalidOnly = false) {
    const container = document.getElementById('results-table-container');
    
    // Filter results
    let results = summary.results;
    if (showInvalidOnly) {
        results = results.filter(r => !r.is_valid);
    }
    
    if (results.length === 0) {
        container.innerHTML = '<p style="text-align: center; color: #999;">No results to display</p>';
        document.getElementById('results-section').style.display = 'block';
        return;
    }
    
    // Build table
    const tableHTML = `
        <table class="results-table">
            <thead>
                <tr>
                    <th>Invoice ID</th>
                    <th>Status</th>
                    <th>Errors</th>
                    <th>Warnings</th>
                    <th>Extracted Data</th>
                    <th>Issues</th>
                </tr>
            </thead>
            <tbody>
                ${results.map((result, index) => {
                    const invoice = currentInvoices[index] || {};
                    return `
                    <tr>
                        <td><strong>${escapeHtml(result.invoice_id)}</strong></td>
                        <td>
                            <span class="status-badge ${result.is_valid ? 'valid' : 'invalid'}">
                                ${result.is_valid ? '✓ Valid' : '✗ Invalid'}
                            </span>
                        </td>
                        <td>${result.errors.length}</td>
                        <td>${result.warnings.length}</td>
                        <td class="invoice-data-cell">
                            ${formatInvoiceData(invoice)}
                        </td>
                        <td class="error-list-cell">
                            ${formatErrorList(result.errors, result.warnings)}
                        </td>
                    </tr>
                `}).join('')}
            </tbody>
        </table>
    `;
    
    container.innerHTML = tableHTML;
    document.getElementById('results-section').style.display = 'block';
}

/**
 * Format extracted invoice data for display
 */
function formatInvoiceData(invoice) {
    if (!invoice || Object.keys(invoice).length === 0) {
        return '<span style="color: #999;">No data</span>';
    }
    
    const fields = [];
    
    // Key fields to display
    if (invoice.invoice_date) fields.push(`📅 ${invoice.invoice_date}`);
    if (invoice.seller_name) fields.push(`🏢 ${invoice.seller_name}`);
    if (invoice.buyer_name) fields.push(`👤 ${invoice.buyer_name}`);
    if (invoice.gross_total) fields.push(`💰 ${invoice.gross_total} ${invoice.currency || ''}`);
    if (invoice.line_items && invoice.line_items.length > 0) fields.push(`📦 ${invoice.line_items.length} items`);
    
    return fields.join('<br>') || '<span style="color: #999;">Minimal data</span>';
}

/**
 * Format error list for display
 */
function formatErrorList(errors, warnings) {
    const errorTags = errors.map(e => 
        `<span class="error-tag" title="${escapeHtml(e.error_message)}">${formatErrorCode(e.error_code)}</span>`
    ).join(' ');
    
    const warningTags = warnings.map(w => 
        `<span class="warning-tag" title="${escapeHtml(w.error_message)}">${formatErrorCode(w.error_code)}</span>`
    ).join(' ');
    
    return errorTags + warningTags || '—';
}

/**
 * Format error code for display (make it more readable)
 */
function formatErrorCode(code) {
    return code.replace(/_/g, ' ').toLowerCase()
        .split(' ')
        .map(word => word.charAt(0).toUpperCase() + word.slice(1))
        .join(' ');
}

/**
 * Export results to JSON or CSV file
 */
function exportResults() {
    if (!currentResults) {
        alert('No results to export');
        return;
    }
    
    const format = document.getElementById('export-format').value;
    const dateStr = new Date().toISOString().split('T')[0];
    
    if (format === 'csv') {
        exportCSV(dateStr);
    } else {
        exportJSON(dateStr);
    }
}

/**
 * Export results to JSON file
 */
function exportJSON(dateStr) {
    const exportData = {
        validation_summary: currentResults,
        extracted_invoices: currentInvoices,
        export_date: new Date().toISOString(),
        export_note: "This report includes validation results and full extracted invoice data"
    };
    
    console.log('=== EXPORTING JSON ===');
    console.log('Export Data:', exportData);
    console.log('Number of invoices being exported:', currentInvoices.length);
    console.log('====================');
    
    const dataStr = JSON.stringify(exportData, null, 2);
    const dataBlob = new Blob([dataStr], { type: 'application/json' });
    
    const url = URL.createObjectURL(dataBlob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `invoice-qc-report-${dateStr}.json`;
    link.click();
    
    URL.revokeObjectURL(url);
}

/**
 * Export results to CSV file
 */
function exportCSV(dateStr) {
    console.log('=== EXPORTING CSV ===');
    console.log('Number of invoices:', currentInvoices.length);
    
    // CSV Headers
    const headers = [
        'Invoice Number',
        'Invoice Date',
        'Due Date',
        'Seller Name',
        'Seller Address',
        'Seller Tax ID',
        'Buyer Name',
        'Buyer Address',
        'Buyer Tax ID',
        'Currency',
        'Net Total',
        'Tax Amount',
        'Tax Rate',
        'Gross Total',
        'Payment Terms',
        'Payment Method',
        'Line Items Count',
        'Is Valid',
        'Error Count',
        'Errors'
    ];
    
    // Build CSV rows
    const rows = [headers];
    
    if (currentResults && currentResults.results) {
        currentResults.results.forEach((result, index) => {
            const invoice = currentInvoices[index] || {};
            const errors = result.errors.map(e => `${e.field}: ${e.message}`).join('; ');
            
            rows.push([
                invoice.invoice_number || '',
                invoice.invoice_date || '',
                invoice.due_date || '',
                invoice.seller_name || '',
                invoice.seller_address || '',
                invoice.seller_tax_id || '',
                invoice.buyer_name || '',
                invoice.buyer_address || '',
                invoice.buyer_tax_id || '',
                invoice.currency || '',
                invoice.net_total || '',
                invoice.tax_amount || '',
                invoice.tax_rate || '',
                invoice.gross_total || '',
                invoice.payment_terms || '',
                invoice.payment_method || '',
                invoice.line_items?.length || 0,
                result.is_valid ? 'Yes' : 'No',
                result.errors.length,
                errors
            ]);
        });
    }
    
    // Convert to CSV string
    const csvContent = rows.map(row => 
        row.map(cell => {
            // Escape quotes and wrap in quotes if contains comma, quote, or newline
            const cellStr = String(cell);
            if (cellStr.includes(',') || cellStr.includes('"') || cellStr.includes('\n')) {
                return '"' + cellStr.replace(/"/g, '""') + '"';
            }
            return cellStr;
        }).join(',')
    ).join('\n');
    
    console.log('CSV rows generated:', rows.length);
    console.log('====================');
    
    // Download CSV
    const dataBlob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(dataBlob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `invoice-qc-report-${dateStr}.csv`;
    link.click();
    
    URL.revokeObjectURL(url);
}

/**
 * Show/hide loading indicator
 */
function showLoading(show) {
    document.getElementById('loading').style.display = show ? 'block' : 'none';
}

/**
 * Hide results sections
 */
function hideResults() {
    document.getElementById('summary-section').style.display = 'none';
    document.getElementById('results-section').style.display = 'none';
}

/**
 * Format file size for display
 */
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

/**
 * Escape HTML to prevent XSS
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
