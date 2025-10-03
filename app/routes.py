import os
import ocrmypdf
from flask import render_template, request, send_from_directory, flash, redirect, url_for
from app import app

# Funcție pentru a verifica dacă extensia fișierului este permisă
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'pdf'}

@app.route('/', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        # Verifică dacă request-ul are un fișier
        if 'file' not in request.files:
            flash('Niciun fișier selectat', 'danger')
            return redirect(request.url)
            
        file = request.files['file']
        
        # Verifică dacă utilizatorul a selectat un fișier
        if file.filename == '':
            flash('Niciun fișier selectat', 'danger')
            return redirect(request.url)
            
        if file and allowed_file(file.filename):
            # Salvează fișierul original în folderul 'uploads'
            original_filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            file.save(original_filepath)
            
            # Definește calea pentru fișierul procesat
            processed_filename = f"processed_{file.filename}"
            processed_filepath = os.path.join(app.config['PROCESSED_FOLDER'], processed_filename)
            
            try:
                flash('Fișierul tău se procesează. Acest lucru poate dura câteva momente...', 'info')
                # Rulează OCRmyPDF
                ocrmypdf.ocr(original_filepath, processed_filepath, skip_text=True, deskew=True)
                
                # Trimite fișierul procesat pentru descărcare
                return redirect(url_for('download_file', filename=processed_filename))

            except Exception as e:
                flash(f'A apărut o eroare la procesare: {str(e)}', 'danger')
                return redirect(request.url)

    return render_template('index.html')

@app.route('/downloads/<filename>')
def download_file(filename):
    # Permite descărcarea fișierului din folderul 'processed'
    return send_from_directory(app.config['PROCESSED_FOLDER'], filename, as_attachment=True)