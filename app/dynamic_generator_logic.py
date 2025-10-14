# app/dynamic_generator_logic.py
import os
from io import BytesIO
import zipfile
from docxtpl import DocxTemplate, RichText
from .mapping_logic import load_mapping
from .template_logic import get_template_path

def _prepare_context(mapping_name, data_text):
    """Helper function to parse data and build the template context."""
    # This function remains the same as the previous version.
    mapping_data = load_mapping(mapping_name)
    if not mapping_data:
        raise ValueError(f"Mapping '{mapping_name}' could not be found.")

    placeholder_mappings = mapping_data.get('__mappings__')
    excel_headers = mapping_data.get('__excel_headers__')

    if not placeholder_mappings or not excel_headers:
        raise ValueError(f"The mapping '{mapping_name}' is incomplete. It must have headers and defined mappings.")

    try:
        pasted_values = data_text.strip().split('\t')
        
        num_headers = len(excel_headers)
        num_values = len(pasted_values)

        if num_values < num_headers:
            pasted_values.extend([''] * (num_headers - num_values))
        elif num_values > num_headers:
            pasted_values = pasted_values[:num_headers]

        data_row_dict = dict(zip(excel_headers, pasted_values))

        context = {}
        rt = RichText('[No data available]', bold=True, highlight='FFFF00')

        for placeholder, excel_column_name in placeholder_mappings.items():
            value = data_row_dict.get(excel_column_name)
            
            if not value or value.isspace():
                context[placeholder] = rt
            else:
                context[placeholder] = value
            
        return context, mapping_data

    except Exception as e:
        raise ValueError(f"Error preparing context: {e}")

def generate_single_dynamic_document(context, template_filename):
    """Generates a single .docx file from a given template and context."""
    template_path = get_template_path(template_filename)
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"The required template '{template_filename}' could not be found.")

    try:
        doc = DocxTemplate(template_path)
        
        # --- CORRECTED LINE ---
        # The unnecessary 'jinja_env' parameter has been removed.
        doc.render(context)
        
        file_stream = BytesIO()
        doc.save(file_stream)
        file_stream.seek(0)
        
        output_filename = f"Generated_{os.path.splitext(template_filename)[0]}.docx"
        
        return file_stream, output_filename
    except Exception as e:
        raise RuntimeError(f"An error occurred during document generation: {e}")

def generate_dynamic_zip_archive(context, mapping_data, mapping_name):
    """Generates a zip archive containing all documents from the mapping."""
    # This function remains the same.
    template_files = mapping_data.get('__templates__', [])
    if not template_files:
        raise ValueError("The mapping does not contain any associated templates.")

    zip_stream = BytesIO()
    with zipfile.ZipFile(zip_stream, 'w', zipfile.ZIP_DEFLATED) as zf:
        for template_filename in template_files:
            try:
                doc_stream, filename = generate_single_dynamic_document(context, template_filename)
                zf.writestr(filename, doc_stream.getvalue())
            except Exception as e:
                print(f"Could not generate {template_filename}: {e}")
                zf.writestr(f"ERROR_{filename}.txt", f"Could not generate this file. Error: {e}")

    zip_stream.seek(0)
    output_filename = f"Document_Archive_{mapping_name}.zip"
    return zip_stream, output_filename