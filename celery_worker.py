import os
import ocrmypdf
import pypdf
import docx
from app import app
from celery import Celery


# Configurează Celery
celery = Celery(
    app.import_name,
    backend=app.config['CELERY_RESULT_BACKEND'],
    broker=app.config['CELERY_BROKER_URL']
)
celery.conf.update(app.config)

# Definește sarcina (task-ul) care va rula în fundal
@celery.task(bind=True)
def process_pdf_task(self, original_path, processed_path):
    # The progress_hook function must be defined here, inside the task
    def progress_hook(unit, done, total):
        percent = int((done / total) * 100)
        self.update_state(
            state='PROGRESS',
            meta={'percent': percent, 'status': f'Procesare... {percent}%'}
        )

    try:
        # Step 1: Create the searchable PDF
        ocrmypdf.ocr(
            original_path, 
            processed_path, 
            #skip_text=True, 
            force_ocr=True,
            deskew=True, 
            language='ron+eng',
            progress_bar=progress_hook, # It is used here
            use_threads=True
        )

        # Step 2: Create the DOCX document
        self.update_state(state='PROGRESS', meta={'percent': 99, 'status': 'Creare document DOCX...'})

        base_filename = os.path.basename(processed_path).replace('.pdf', '.docx')
        docx_path = os.path.join(app.config['PROCESSED_DOCX_FOLDER'], base_filename)

        doc = docx.Document()

        with open(processed_path, 'rb') as f:
            reader = pypdf.PdfReader(f)
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    doc.add_paragraph(text)

        doc.save(docx_path)

        return {'status': 'SUCCESS', 'message': 'Fișiere procesate cu succes.', 'percent': 100}
    except Exception as e:
        # ... (error handling code remains the same)
        return {'status': 'FAILURE', 'message': str(e), 'percent': 0}