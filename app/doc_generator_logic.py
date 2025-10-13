import os
from flask import Flask, render_template, request, send_file, flash
from docxtpl import DocxTemplate
from datetime import datetime
import openpyxl
from io import BytesIO

app = Flask(__name__)
app.secret_key = 'supersecretkey' 

# UPDATED: A single dictionary, ignoring the first "C9" column
HEADER_MAP = {
    "C9": "c9_investitia",
    "Reforma/ Investitia": "reforma_investitia",
    "Beneficiar": "beneficiar",
    "CF": "cf",
    "Nr contract finantare": "nr_contract_finantare",
    "Responsabil financiar": "responsabil_financiar",
    "Biblioraft": "biblioraft",
    "CUI beneficiar": "cui_beneficiar",
    "Cerere de transfer avans/ rest de plata/ distincta/ raport de cheltuieli": "tip_cerere",
    "Nr./data inregistrare MCID/ANC cerere de transfer avans/ rest de plata/ distincita/ raport de cheltuieli": "nr_data_inregistrare",
    "Luna platii/autorizarii (autorizarii raportului)": "luna_platii",
    "Data platii conform extras de cont": "data_platii_extras",
    "Nr. OP": "nr_op",
    "Data OP": "data_op",
    "Articol bugetar FINANTARE PNRR": "art_bugetar_pnrr",
    "Articol bugetar TVA": "art_bugetar_tva",
    "Valoare totala solicitata de beneficiar": "val_totala_solicitata",
    "Finantare PNRR": "finantare_pnrr_solicitata",
    "TVA aferent finantare PNRR": "tva_pnrr_solicitat",
    "Valoare totala acceptata la plata de CRI": "val_totala_acceptata",
    "Finantare PNRR (acceptata)": "finantare_pnrr_acceptata", # Assumed second instance
    "TVA aferent finantare PNRR (acceptat)": "tva_pnrr_acceptat", # Assumed second instance
    "Tip procedura achizitie daca este cazul pentru R1 si R2": "tip_procedura_achizitie",
    "Observatii": "observatii",
    "Cofinantare": "cofinantare"
}
# Note: I've made the duplicate headers unique, like "Finantare PNRR (acceptata)". 
# Please adjust the text in quotes if your actual header is different.

def parse_pasted_excel_row(pasted_text):
    """
    Parses a tab-separated string, skipping the first element, and maps it to the clean keys.
    """
    # Slice [1:] to ignore the first column from the pasted text
    values = pasted_text.strip().split('\t')[1:]
    # Use the values from the HEADER_MAP dictionary as the keys
    return dict(zip(HEADER_MAP.values(), values))

def parse_excel_file(file_storage):
    """Parses key-value data from an uploaded Excel file."""
    context = {}
    workbook = openpyxl.load_workbook(file_storage)
    sheet = workbook.active
    for row in sheet.iter_rows(min_row=1, max_col=2, values_only=True):
        if row[0] and row[1] is not None:
            context[str(row[0]).strip()] = str(row[1]).strip()
    return context

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        context = {'date': datetime.now().strftime("%Y-%m-%d")}
        
        try:
            if 'text_data' in request.form and request.form['text_data']:
                user_data = parse_pasted_excel_row(request.form['text_data'])
                context.update(user_data)
            
            elif 'excel_file' in request.files and request.files['excel_file'].filename:
                file = request.files['excel_file']
                user_data = parse_excel_file(file)
                context.update(user_data)
            
            else:
                flash("No data provided. Please paste data or upload a file.")
                return render_template('index.html')

            doc = DocxTemplate("template.docx")
            doc.render(context)
            
            file_stream = BytesIO()
            doc.save(file_stream)
            file_stream.seek(0)
            
            output_filename = f"output_{datetime.now().strftime('%Y%m%d%H%M%S')}.docx"
            
            return send_file(
                file_stream,
                as_attachment=True,
                download_name=output_filename,
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            
        except Exception as e:
            flash(f"An error occurred: {e}")
            return render_template('index.html')

    return render_template('index.html')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)