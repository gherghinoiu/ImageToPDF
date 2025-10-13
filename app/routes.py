import os
import ocrmypdf
from flask import render_template, request, send_from_directory, flash, redirect, url_for, jsonify
from app import app
import pypdf
import re
import docx
from .doc_generator_logic import *
from datetime import datetime
#from celery_worker import process_pdf_task # Importă sarcina Celery
#from celery.result import AsyncResult
#from celery_worker import celery

# Funcție pentru a verifica dacă extensia fișierului este permisă
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'pdf'}

@app.route('/doc-generator', methods=['GET', 'POST'])
def doc_generator():
    if request.method == 'POST':
        url = request.form.get('url')
        if not url:
            flash('Te rugăm să introduci un URL valid.', 'danger')
            return render_template('docGenerator.html')

        # Create a unique filename for the document
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"generated_doc_{timestamp}.docx"
        save_path = os.path.join(app.config['GENERATED_DOCS_FOLDER'], filename)

        # Call the logic function to create the document
        success = generate_document_from_url(url, save_path)
        
        if success:
            return render_template('docGenerator.html', filename=filename)
        else:
            flash('A apărut o eroare la generarea documentului.', 'danger')
            return render_template('docGenerator.html')

    return render_template('docGenerator.html')


@app.route('/download_generated/<filename>')
def download_generated_doc(filename):
    return send_from_directory(app.config['GENERATED_DOCS_FOLDER'], filename, as_attachment=True)@app.route('/doc-generator', methods=['GET', 'POST'])
def doc_generator():
    if request.method == 'POST':
        url = request.form.get('url')
        if not url:
            flash('Te rugăm să introduci un URL valid.', 'danger')
            return render_template('docGenerator.html')

        # Create a unique filename for the document
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"generated_doc_{timestamp}.docx"
        save_path = os.path.join(app.config['GENERATED_DOCS_FOLDER'], filename)

        # Call the logic function to create the document
        success = generate_document_from_url(url, save_path)
        
        if success:
            return render_template('docGenerator.html', filename=filename)
        else:
            flash('A apărut o eroare la generarea documentului.', 'danger')
            return render_template('docGenerator.html')

    return render_template('docGenerator.html')


@app.route('/download_generated/<filename>')
def download_generated_doc(filename):
    return send_from_directory(app.config['GENERATED_DOCS_FOLDER'], filename, as_attachment=True)

@app.route('/', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('Niciun fișier selectat', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        
        if file.filename == '':
            flash('Niciun fișier selectat', 'danger')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            # ADAUGĂ IMPORTUL AICI
            from celery_worker import process_pdf_task

            original_filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            processed_filename = f"processed_{file.filename}"
            processed_filepath = os.path.join(app.config['PROCESSED_FOLDER'], processed_filename)
            
            file.save(original_filepath)
            
            # Pornește sarcina în fundal cu .delay()
            task = process_pdf_task.delay(original_filepath, processed_filepath)
            
            # Redirecționează către pagina de status, trimițând ID-ul sarcinii
            return redirect(url_for('task_status', task_id=task.id, filename=processed_filename))

    return render_template('index.html')

@app.route('/status/<task_id>/<filename>')
def task_status(task_id, filename):
    # Afișează pagina de status
    return render_template('status.html', task_id=task_id, filename=filename)

@app.route('/get_task_status/<task_id>')
def get_task_status(task_id):
    from celery_worker import celery
    task = celery.AsyncResult(task_id)
    
    if task.state == 'PENDING':
        response = {'state': task.state, 'status': 'În așteptare...', 'percent': 0}
    
    # Add a new condition for the PROGRESS state
    elif task.state == 'PROGRESS':
        response = {
            'state': task.state,
            'status': task.info.get('status', ''),
            'percent': task.info.get('percent', 0)
        }
    
    elif task.state != 'FAILURE':
        response = {
            'state': task.state,
            'status': task.info.get('message', '') if task.info else 'Procesare...',
            'percent': 100 # Task is done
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
    # Permite descărcarea fișierului din folderul 'processed'
    return send_from_directory(app.config['PROCESSED_FOLDER'], filename, as_attachment=True)

@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        query = request.form.get('query', '').lower() # Lowercase the query once
        if not query:
            flash('Te rugăm să introduci un text pentru căutare.', 'warning')
            return render_template('search.html')

        docx_folder = app.config['PROCESSED_DOCX_FOLDER']
        found_files = []

        # Iterate through the .docx files
        for docx_filename in os.listdir(docx_folder):
            if docx_filename.lower().endswith('.docx'):
                filepath = os.path.join(docx_folder, docx_filename)
                try:
                    doc = docx.Document(filepath)
                    # Search each paragraph
                    for para in doc.paragraphs:
                        if query in para.text.lower():
                            # If found, add the ORIGINAL PDF filename to the list
                            pdf_filename = docx_filename.replace('.docx', '.pdf')
                            found_files.append(pdf_filename)
                            break # Move to the next docx file
                except Exception as e:
                    print(f"Could not read {docx_filename}: {e}")

        return render_template('search.html', results=found_files, query=request.form.get('query', ''))

    return render_template('search.html')