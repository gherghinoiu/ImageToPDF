# app/doc_generator_logic.py
import os
from docxtpl import DocxTemplate
from datetime import datetime
import openpyxl
from io import BytesIO

# This dictionary of headers should remain here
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
    "Finantare PNRR (acceptata)": "finantare_pnrr_acceptata",
    "TVA aferent finantare PNRR (acceptat)": "tva_pnrr_acceptat",
    "Tip procedura achizitie daca este cazul pentru R1 si R2": "tip_procedura_achizitie",
    "Observatii": "observatii",
    "Cofinantare": "cofinantare"
}

def parse_pasted_excel_row(pasted_text):
    """
    Parses a tab-separated string from Excel and maps it to the HEADER_MAP.
    """
    values = pasted_text.strip().split('\t')[1:]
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

def generate_document_from_data(text_data, excel_file):
    """
    Generates a DOCX document from either pasted text or an Excel file.
    Returns a file stream for download and a filename.
    If there's an error, it returns None and an error message.
    """
    context = {'date': datetime.now().strftime("%Y-%m-%d")}

    try:
        if text_data:
            user_data = parse_pasted_excel_row(text_data)
            context.update(user_data)

        elif excel_file and excel_file.filename:
            user_data = parse_excel_file(excel_file)
            context.update(user_data)

        else:
            return None, "No data was provided. Please paste data or upload a file."

        # Construct the correct path to the template file
        # This assumes your template.docx is in the root directory of the project
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        template_path = os.path.join(project_root, 'template.docx')

        doc = DocxTemplate(template_path)
        doc.render(context)

        # Save the document to a memory stream
        file_stream = BytesIO()
        doc.save(file_stream)
        file_stream.seek(0)

        output_filename = f"Generated_Document_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"

        return file_stream, output_filename

    except Exception as e:
        # Return a user-friendly error message
        return None, f"An error occurred while generating the document: {e}"