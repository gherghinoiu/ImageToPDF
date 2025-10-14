# app/dynamic_generator_logic.py
import os
from io import BytesIO
import zipfile
from datetime import datetime
from docxtpl import DocxTemplate, RichText

# --- MODIFIED: We need the placeholder extraction function here now ---
from .mapping_logic import load_mapping, get_placeholders_from_templates
from .template_logic import get_template_path

def _prepare_context(mapping_name, data_text):
    """Helper function to parse data and build the template context."""
    mapping_data = load_mapping(mapping_name)
    if not mapping_data:
        raise ValueError(f"Mapping '{mapping_name}' could not be found.")

    placeholder_mappings = mapping_data.get('__mappings__', {})
    excel_headers = mapping_data.get('__excel_headers__', [])
    template_files = mapping_data.get('__templates__', [])

    if not all([excel_headers, template_files]):
        raise ValueError(f"The mapping '{mapping_name}' is incomplete. It must have headers and at least one template.")

    try:
        # --- NEW LOGIC TO PREVENT ERRORS ---
        
        # 1. Get ALL placeholders from the associated template files.
        template_paths = [get_template_path(t) for t in template_files]
        all_placeholders = get_placeholders_from_templates(template_paths)

        # 2. Parse the user's pasted data.
        pasted_values = data_text.strip().split('\t')
        num_headers = len(excel_headers)
        if len(pasted_values) < num_headers:
            pasted_values.extend([''] * (num_headers - len(pasted_values)))
        data_row_dict = dict(zip(excel_headers, pasted_values[:num_headers]))

        # 3. Build the context, ensuring every placeholder has a value.
        context = {'date': datetime.now().strftime("%Y-%m-%d")}
        
        # Define our RichText styles for different warnings
        rt_no_data = RichText('[No data available]', bold=True, highlight='FFFF00') # Yellow
        rt_no_mapping = RichText('[Placeholder has no mapping]', bold=True, highlight='FFC7CE') # Red

        for placeholder in all_placeholders:
            # Check if the placeholder from the template has a mapping defined.
            if placeholder in placeholder_mappings:
                column_name = placeholder_mappings[placeholder]
                value = data_row_dict.get(column_name)
                # If the mapped column has no data, show the yellow warning.
                if not value or value.isspace():
                    context[placeholder] = rt_no_data
                else:
                    context[placeholder] = value
            else:
                # If the placeholder is not in the mapping at all, show the red warning.
                context[placeholder] = rt_no_mapping
        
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
        doc.render(context) # This will no longer raise an UndefinedError
        
        file_stream = BytesIO()
        doc.save(file_stream)
        file_stream.seek(0)
        
        output_filename = f"Generated_{os.path.splitext(template_filename)[0]}.docx"
        
        return file_stream, output_filename
    except Exception as e:
        # Generic error for other potential issues during rendering.
        raise RuntimeError(f"An error occurred while generating '{template_filename}': {e}")


def generate_dynamic_zip_archive(context, mapping_data, mapping_name):
    """Generates a zip archive containing all documents from the mapping."""
    # This function does not need any changes.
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