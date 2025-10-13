import os
from flask import Flask

# Inițializarea aplicației Flask
app = Flask(__name__)
app.config['SECRET_KEY'] = 'some_secret_key'

# Adaugă configurația pentru Broker (Redis)
app.config['CELERY_BROKER_URL'] = 'redis://localhost:6379/0'
app.config['CELERY_RESULT_BACKEND'] = 'redis://localhost:6379/0'

# Configurare pentru directoarele de upload și procesare
# Se asigură că aceste foldere există
APP_ROOT = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(APP_ROOT, '..', 'uploads')
PROCESSED_FOLDER = os.path.join(APP_ROOT, '..', 'processed')
PROCESSED_DOCX_FOLDER = os.path.join(APP_ROOT, '..', 'processed_docx')
GENERATED_DOCS_FOLDER = os.path.join(APP_ROOT, '..', 'generated_docs') # <-- Add this

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_DOCX_FOLDER, exist_ok=True)
os.makedirs(GENERATED_DOCS_FOLDER, exist_ok=True) # <-- And this


app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER
app.config['PROCESSED_DOCX_FOLDER'] = PROCESSED_DOCX_FOLDER
app.config['GENERATED_DOCS_FOLDER'] = GENERATED_DOCS_FOLDER # <-- And this



# Importă rutele după inițializarea aplicației pentru a evita erorile circulare
from app import routes