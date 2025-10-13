# app/routes.py

import os
from flask import render_template, request, send_from_directory, flash, redirect, url_for, jsonify, send_file
from app import app
from datetime import datetime

# Import the document generator logic
from .doc_generator_logic import generate_document_from_data
from app.doc_generator_v2_logic import parse_excel_row_v2, encode_data, decode_data, generate_single_document_v2, generate_zip_archive_v2

# --- Helper Function ---
def allowed_file(filename):
    """Checks if the file extension is allowed (only .pdf)."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'pdf'}

# --- Main Application Routes ---

# 1. Main page for PDF uploads
@app.route('/', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file part', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('No selected file', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            # Import the celery task right before using it
            from celery_worker import process_pdf_task

            original_filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            processed_filename = f"processed_{file.filename}"
            processed_filepath = os.path.join(app.config['PROCESSED_FOLDER'], processed_filename)
            
            file.save(original_filepath)
            
            # Start the background task
            task = process_pdf_task.delay(original_filepath, processed_filepath)
            
            # Redirect to the status page
            return redirect(url_for('task_status', task_id=task.id, filename=processed_filename))

    return render_template('index.html')

# 2. Document generator page
@app.route('/doc-generator', methods=['GET', 'POST'])
def doc_generator():
    if request.method == 'POST':
        text_data = request.form.get('text_data')
        excel_file = request.files.get('excel_file')

        if not text_data and not (excel_file and excel_file.filename):
            flash('Please provide data by pasting text or uploading an Excel file.', 'warning')
            return render_template('docGenerator.html')

        file_stream, result = generate_document_from_data(text_data, excel_file)

        if file_stream:
            return send_file(
                file_stream,
                as_attachment=True,
                download_name=result,
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
        else:
            flash(result, 'danger')
            return render_template('docGenerator.html')

    return render_template('docGenerator.html')

# 3. Search page
@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        query = request.form.get('query', '')
        if not query:
            flash('Please enter text to search.', 'warning')
            return render_template('search.html')

        # Import docx here as it's only used in this route
        import docx
        docx_folder = app.config['PROCESSED_DOCX_FOLDER']
        found_files = []

        for docx_filename in os.listdir(docx_folder):
            if docx_filename.lower().endswith('.docx'):
                filepath = os.path.join(docx_folder, docx_filename)
                try:
                    doc = docx.Document(filepath)
                    for para in doc.paragraphs:
                        if query.lower() in para.text.lower():
                            pdf_filename = docx_filename.replace('.docx', '.pdf')
                            if pdf_filename not in found_files:
                                found_files.append(pdf_filename)
                            break 
                except Exception as e:
                    print(f"Could not read {docx_filename}: {e}")

        return render_template('search.html', results=found_files, query=query)

    return render_template('search.html')

# --- Celery Task and Download Routes ---

@app.route('/status/<task_id>/<filename>')
def task_status(task_id, filename):
    return render_template('status.html', task_id=task_id, filename=filename)

@app.route('/get_task_status/<task_id>')
def get_task_status(task_id):
    from celery_worker import celery
    task = celery.AsyncResult(task_id)
    
    if task.state == 'PENDING':
        response = {'state': task.state, 'status': 'Pending...', 'percent': 0}
    elif task.state == 'PROGRESS':
        response = {
            'state': task.state,
            'status': task.info.get('status', ''),
            'percent': task.info.get('percent', 0)
        }
    elif task.state != 'FAILURE':
        response = {
            'state': task.state,
            'status': 'Task complete!',
            'percent': 100
        }
    else: # FAILURE
        response = {
            'state': task.state,
            'status': str(task.info),
            'percent': 0
        }
    return jsonify(response)

@app.route('/downloads/<filename>')
def download_file(filename):
    return send_from_directory(app.config['PROCESSED_FOLDER'], filename, as_attachment=True)

@app.route('/doc-generator-v2', methods=['GET', 'POST'])
def doc_generator_v2():
    if request.method == 'POST':
        text_data = request.form.get('text_data')
        if not text_data:
            flash('Please paste your Excel data.', 'warning')
            return render_template('doc_generator_v2.html')

        try:
            # Parse the data to show the title on the page
            processed_data = parse_excel_row_v2(text_data)
            # Encode the data to safely pass it to the download step
            encoded_data = encode_data(processed_data)

            return render_template(
                'doc_generator_v2.html', 
                text_data=text_data, 
                processed_data=processed_data,
                encoded_data=encoded_data
            )
        except Exception as e:
            flash(f"Error processing data: {e}", "danger")
            return render_template('doc_generator_v2.html', text_data=text_data)

    # For a GET request, just show the initial page
    return render_template('doc_generator_v2.html')

@app.route('/download-document-v2', methods=['POST'])
def download_document_v2():
    try:
        encoded_data = request.form.get('encoded_data')
        doc_type = request.form.get('doc_type')

        # Decode the data back into a dictionary
        context = decode_data(encoded_data)

        if doc_type == "all":
            # Generate the zip archive
            file_stream, filename = generate_zip_archive_v2(context)
            mimetype = 'application/zip'
        else:
            # Generate a single document
            file_stream, filename = generate_single_document_v2(context, doc_type)
            mimetype = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'

        return send_file(
            file_stream,
            as_attachment=True,
            download_name=filename,
            mimetype=mimetype
        )
    except Exception as e:
        flash(f"Could not generate the document. Error: {e}", "danger")
        return redirect(url_for('doc_generator_v2'))
