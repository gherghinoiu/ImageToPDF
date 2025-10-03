import os
from flask import Flask

# Inițializarea aplicației Flask
app = Flask(__name__)

# Configurare pentru directoarele de upload și procesare
# Se asigură că aceste foldere există
APP_ROOT = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(APP_ROOT, '..', 'uploads')
PROCESSED_FOLDER = os.path.join(APP_ROOT, '..', 'processed')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER

# Importă rutele după inițializarea aplicației pentru a evita erorile circulare
from app import routes