import os
from io import BytesIO
from docxtpl import DocxTemplate
from flask import flash

# We need to import the logic from our other new modules
from .mapping_logic import load_mapping
from .template_logic import get_template_path


def generate_dynamic_document(mapping_name, header_text, data_text):
    """
    Generates a .docx file using a saved mapping, a pasted header row, and a pasted data row.
    This version is robust against missing trailing data columns.
    """
    # 1. Load the mapping which tells us {placeholder: excel_column_name}
    mapping_data = load_mapping(mapping_name)
    if not mapping_data:
        return None, f"Mapping '{mapping_name}' could not be found."

    placeholder_mappings = mapping_data.get('__mappings__')
    if not placeholder_mappings:
        return None, f"The mapping '{mapping_name}' is incomplete."

    # 2. Get the associated template file
    template_filename = mapping_data.get('__template__')
    if not template_filename:
        return None, "The mapping is not linked to a template."
        
    template_path = get_template_path(template_filename)
    if not os.path.exists(template_path):
        return None, f"The required template '{template_filename}' could not be found."

    # 3. Use the pasted header row to correctly interpret the pasted data row
    try:
        pasted_headers = header_text.strip().split('\t')
        pasted_values = data_text.strip().split('\t')
        
        # --- NEW ROBUSTNESS LOGIC ---
        num_headers = len(pasted_headers)
        num_values = len(pasted_values)

        # If data row is shorter (due to empty trailing cells), pad it with placeholders.
        if num_values < num_headers:
            pasted_values.extend(['[Data not available]'] * (num_headers - num_values))
        # If data row is somehow longer, truncate it to match the header length.
        elif num_values > num_headers:
            pasted_values = pasted_values[:num_headers]
        # --- END OF NEW LOGIC ---

        # Create a dictionary mapping the actual headers to their values: {header: value}
        data_row_dict = dict(zip(pasted_headers, pasted_values))

        # 4. Build the final context for the template
        context = {}
        for placeholder, excel_column_name in placeholder_mappings.items():
            # Use the mapped column name to look up the correct value from the data
            value = data_row_dict.get(excel_column_name, f"'{excel_column_name}' NOT FOUND")
            context[placeholder] = value
            
    except Exception as e:
        return None, f"Error parsing your pasted data: {e}"

    # 5. Render the document
    try:
        doc = DocxTemplate(template_path)
        doc.render(context)
        
        file_stream = BytesIO()
        doc.save(file_stream)
        file_stream.seek(0)
        
        output_filename = f"Generated_{mapping_name}.docx"
        
        return file_stream, output_filename
    except Exception as e:
        return None, f"An error occurred during document generation: {e}"