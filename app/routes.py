# app/routes.py

import os
from flask import session, render_template, request, send_from_directory, flash, redirect, url_for, jsonify, send_file
from app import app
from datetime import datetime
from app.mapping_logic import save_mapping, load_all_mappings, load_mapping, delete_mapping, get_placeholders_from_templates
from app.template_logic import save_template, load_all_templates, delete_template, get_template_path
from app.dynamic_generator_logic import _prepare_context, generate_single_dynamic_document, generate_dynamic_zip_archive
from .doc_generator_logic import generate_document_from_data
from app.doc_generator_v2_logic import parse_excel_row_v2, encode_data, decode_data, generate_single_document_v2, generate_zip_archive_v2
import traceback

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

# In app/routes.py, replace the manage_mappings function

@app.route('/manage-mappings', methods=['GET', 'POST'])
def manage_mappings():
    all_templates = load_all_templates()
    placeholders = []
    selected_templates = [] # <-- Changed to a list
    excel_columns = []
    edit_mapping_name = ""
    current_mapping = None

    if request.method == 'POST':
        # --- MODIFIED: Get a list of templates ---
        selected_templates = request.form.getlist('selected_templates')
        mapping_name = request.form.get('mapping_name')
        excel_headers_str = request.form.get('excel_headers')
        action = request.form.get('action')

        if excel_headers_str:
            excel_columns = excel_headers_str.strip().split('\t')

        if action == 'save':
            if selected_templates and mapping_name and excel_columns:
                # --- MODIFIED: Store a list of templates ---
                new_mapping_data = {
                    '__templates__': selected_templates,
                    '__excel_headers__': excel_columns,
                    '__mappings__': {}
                }
                
                # We need to get placeholders to know what to save
                template_paths = [get_template_path(t) for t in selected_templates]
                placeholders = get_placeholders_from_templates(template_paths)

                for p in placeholders:
                    selected_col = request.form.get(f'placeholder_{p}')
                    if selected_col:
                        new_mapping_data['__mappings__'][p] = selected_col
                
                original_name = request.form.get('original_name')
                if original_name and original_name != mapping_name:
                    delete_mapping(original_name)

                save_mapping(mapping_name, new_mapping_data)
                return redirect(url_for('manage_mappings'))
            else:
                flash("Template(s), Mapping Name, and Headers are required to save.", "danger")

    # Logic for GET request or page updates
    edit_name = request.args.get('edit')
    if edit_name:
        loaded_map = load_mapping(edit_name)
        if loaded_map:
            edit_mapping_name = edit_name
            # --- MODIFIED: Load a list of templates ---
            selected_templates = loaded_map.get('__templates__', [])
            excel_columns = loaded_map.get('__excel_headers__', [])
            current_mapping = loaded_map.get('__mappings__', {})

    if selected_templates:
        template_paths = [get_template_path(t) for t in selected_templates]
        # --- MODIFIED: Use the new function name ---
        placeholders = get_placeholders_from_templates(template_paths)

    return render_template('manage_mappings.html',
                           mappings=load_all_mappings(),
                           all_templates=all_templates,
                           selected_templates=selected_templates, # <-- Pass the list
                           placeholders=placeholders,
                           excel_columns=excel_columns,
                           edit_mapping_name=edit_mapping_name,
                           current_mapping=current_mapping)

@app.route('/delete-mapping/<name>')
def delete_mapping_route(name):
    delete_mapping(name)
    return redirect(url_for('manage_mappings'))

# Add these two new routes to the end of app/routes.py

@app.route('/manage-templates', methods=['GET', 'POST'])
def manage_templates():
    # This route handles uploading and listing custom templates.
    if request.method == 'POST':
        # Check if the post request has the file part
        if 'template_file' not in request.files:
            flash('No file part in the request.', 'danger')
            return redirect(request.url)

        file = request.files['template_file']
        save_template(file) # The save_template function will handle success/error flashing
        return redirect(url_for('manage_templates'))

    # For a GET request, just load and display the list of templates
    templates = load_all_templates()
    return render_template('manage_templates.html', templates=templates)

@app.route('/delete-template/<filename>')
def delete_template_route(filename):
    # This route handles deleting a template.
    delete_template(filename)
    return redirect(url_for('manage_templates'))

@app.route('/dynamic-generator', methods=['GET', 'POST'])
def dynamic_generator():
    if request.method == 'POST':
        mapping_name = request.form.get('mapping_name')
        data_text = request.form.get('data_text')
        
        if not all([mapping_name, data_text]):
            flash("Please select a mapping and paste your data row.", "warning")
            return redirect(url_for('dynamic_generator'))
        
        try:
            # Load mapping to verify it exists and get templates
            mapping_data = load_mapping(mapping_name)
            if not mapping_data:
                raise ValueError(f"Mapping '{mapping_name}' could not be found.")
            
            # Store RAW data in session instead of encoding (better for debugging)
            from flask import session
            session['mapping_name'] = mapping_name
            session['data_text'] = data_text
            
            templates = mapping_data.get('__templates__', [])
            
            # Verify templates exist
            missing_templates = []
            for tmpl in templates:
                tmpl_path = get_template_path(tmpl)
                if not os.path.exists(tmpl_path):
                    missing_templates.append(f"{tmpl} (expected at: {tmpl_path})")
            
            if missing_templates:
                flash(f"ERROR: Missing template files: {', '.join(missing_templates)}", "danger")
                return render_template('dynamic_generator.html',
                                     all_mappings=load_all_mappings(),
                                     mapping_name=mapping_name,
                                     data_text=data_text)
            
            return render_template('dynamic_generator.html',
                                 all_mappings=load_all_mappings(),
                                 mapping_name=mapping_name,
                                 data_text=data_text,
                                 processed=True,
                                 templates=templates)
                                 
        except Exception as e:
            flash(f"ERROR: {str(e)}", 'danger')
            print(f"ERROR in dynamic_generator: {str(e)}")
            print(traceback.format_exc())
            return redirect(url_for('dynamic_generator'))
    
    all_mappings = load_all_mappings()
    return render_template('dynamic_generator.html', all_mappings=all_mappings)


@app.route('/download-dynamic-document', methods=['POST'])
def download_dynamic_document():
    try:
        from flask import session
        
        # Get data from session
        mapping_name = session.get('mapping_name')
        data_text = session.get('data_text')
        doc_type = request.form.get('doc_type')
        
        if not all([mapping_name, data_text]):
            flash("Session expired. Please process your data again.", "warning")
            return redirect(url_for('dynamic_generator'))
        
        print(f"\n=== DOWNLOAD REQUEST ===")
        print(f"Mapping: {mapping_name}")
        print(f"Doc type: {doc_type}")
        print(f"Data length: {len(data_text)} characters")
        
        # Prepare context NOW (not encoded)
        context, mapping_data = _prepare_context(mapping_name, data_text)
        
        print(f"Context prepared with {len(context)} keys")
        
        if doc_type == "all":
            file_stream, filename = generate_dynamic_zip_archive(context, mapping_data, mapping_name)
            mimetype = 'application/zip'
        else:
            file_stream, filename = generate_single_dynamic_document(context, doc_type)
            mimetype = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        
        print(f"Generated file: {filename}")
        
        return send_file(
            file_stream,
            as_attachment=True,
            download_name=filename,
            mimetype=mimetype
        )
        
    except Exception as e:
        error_msg = f"Could not generate document(s). Error: {str(e)}"
        flash(error_msg, "danger")
        print(f"ERROR in download_dynamic_document: {error_msg}")
        print(traceback.format_exc())
        return redirect(url_for('dynamic_generator'))