# --- START: NEW LOGIC FOR V2 DOCUMENT GENERATOR ---
import os
from docxtpl import DocxTemplate
from datetime import datetime
import openpyxl
from io import BytesIO
import zipfile
import base64

# This new header map is for your second Excel format.
# I've mapped all the columns you provided to simple, usable names.
HEADER_MAP_V2 = {
    "Column14": "col_14",
    "Column15": "col_15",
    "CF": "cf",
    "CONTRACT": "contract",
    "TITLU": "titlu",
    "Beneficiar": "beneficiar",
    "CT": "ct",
    "Q": "q",
    "Perioada": "perioada",
    "Valoare CT cu TVA": "val_ct_cu_tva",
    "Valoare CT": "val_ct",
    "TVA CT": "tva_ct",
    "Valoare totala CTRP": "val_totala_ctrp",
    "CTRP": "ctrp",
    "TVA CTRP": "tva_ctrp",
    "NR. CT": "nr_ct",
    "Data CT": "data_ct",
    "Data plata CT": "data_plata_ct",
    "STATUS": "status",
    "Ofiter VF": "ofiter_vf",
    "Clarificari 1": "clarificari_1",
    "Raspuns clarificari 1": "raspuns_clarificari_1",
    "Clarificari 2": "clarificari_2",
    "Raspuns clarificari 2": "raspuns_clarificari_2",
    "OBS": "obs",
    "Data VF": "data_vf",
    "Data VT+A": "data_vt_a",
    "Column26": "col_26",
    "Nr. DGGCPNRR": "nr_dggcpnrr",
    "Data DG": "data_dg",
    "Column29": "col_29", "Column30": "col_30", "Column31": "col_31",
    "Column32": "col_32", "Column33": "col_33", "Column34": "col_34",
    "Column35": "col_35", "Column36": "col_36", "Column37": "col_37",
    "Column38": "col_38", "Column39": "col_39", "Column40": "col_40",
    "Column41": "col_41", "Column42": "col_42", "Column43": "col_43",
    "Column44": "col_44", "Column45": "col_45", "Column46": "col_46",
    "Column47": "col_47", "Column48": "col_48",
}

def parse_excel_row_v2(pasted_text):
    """
    Parses a tab-separated string for the V2 document set.
    """
    values = pasted_text.strip().split('\t')
    return dict(zip(HEADER_MAP_V2.values(), values))

def encode_data(data):
    """Encodes a dictionary into a URL-safe base64 string."""
    return base64.urlsafe_b64encode(str(data).encode()).decode()

def decode_data(encoded_str):
    """Decodes a URL-safe base64 string back into a dictionary."""
    return eval(base64.urlsafe_b64decode(encoded_str.encode()).decode())

def generate_single_document_v2(context, doc_type):
    """
    Generates one of the three new document types.
    """
    # This dictionary maps the document type to its template file.
    # Make sure you create these template files in your project root!
    template_files = {
    "doc1": "template_fisa_verificare.docx",
    "doc2": "template_nota_fundamentare.docx",
    "doc3": "template_raport_aut_cheltuieli.docx",
}
    
    template_name = template_files.get(doc_type)
    if not template_name:
        raise ValueError("Invalid document type specified.")

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_path = os.path.join(project_root, template_name)
    
    doc = DocxTemplate(template_path)
    doc.render(context)
    
    file_stream = BytesIO()
    doc.save(file_stream)
    file_stream.seek(0)
    
    output_filename = f"{context.get('titlu', 'document')}_{doc_type}.docx"
    return file_stream, output_filename

def generate_zip_archive_v2(context):
    """
    Generates all three V2 documents and packages them into a zip archive.
    """
    zip_stream = BytesIO()
    with zipfile.ZipFile(zip_stream, 'w', zipfile.ZIP_DEFLATED) as zf:
        for doc_type in ["doc1", "doc2", "doc3"]:
            doc_stream, filename = generate_single_document_v2(context, doc_type)
            # Add the document to the zip file
            zf.writestr(filename, doc_stream.getvalue())

    zip_stream.seek(0)
    output_filename = f"Document_Archive_{context.get('titlu', 'archive')}.zip"
    return zip_stream, output_filename

# --- END: NEW LOGIC FOR V2 DOCUMENT GENERATOR ---