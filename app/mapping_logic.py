import os
import json
from flask import flash

# Define the path to the folder where mappings will be stored.
MAPPINGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mappings')
os.makedirs(MAPPINGS_DIR, exist_ok=True) # Ensure the directory exists

def get_mapping_filepath(mapping_name):
    """Generates a clean, safe filename for a mapping."""
    # Basic sanitization to prevent directory traversal issues
    clean_name = "".join(c for c in mapping_name if c.isalnum() or c in (' ', '_', '-')).rstrip()
    return os.path.join(MAPPINGS_DIR, f"{clean_name}.json")

# In app/mapping_logic.py

def save_mapping(mapping_name, mapping_data):
    """Saves a mapping dictionary to a JSON file."""
    if not mapping_name:
        flash("Mapping name cannot be empty.", "danger")
        return False
    
    # Ensure the template is part of the data to be saved
    if '__template__' not in mapping_data or not mapping_data['__template__']:
        flash("A template must be selected to save a mapping.", "danger")
        return False

    filepath = get_mapping_filepath(mapping_name)
    
    try:
        with open(filepath, 'w') as f:
            json.dump(mapping_data, f, indent=4)
        flash(f"Mapping '{mapping_name}' saved successfully!", "success")
        return True
    except Exception as e:
        flash(f"Error saving mapping: {e}", "danger")
        return False

def load_all_mappings():
    """Loads the names of all available mapping files."""
    mappings = []
    for filename in os.listdir(MAPPINGS_DIR):
        if filename.endswith(".json"):
            # Return the name without the .json extension
            mappings.append(filename[:-5])
    return mappings

def load_mapping(mapping_name):
    """Loads a single mapping from its JSON file."""
    filepath = get_mapping_filepath(mapping_name)
    if not os.path.exists(filepath):
        return None
    
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading mapping {mapping_name}: {e}")
        return None

def delete_mapping(mapping_name):
    """Deletes a mapping file."""
    filepath = get_mapping_filepath(mapping_name)
    if os.path.exists(filepath):
        try:
            os.remove(filepath)
            flash(f"Mapping '{mapping_name}' deleted.", "success")
            return True
        except Exception as e:
            flash(f"Error deleting mapping: {e}", "danger")
            return False
    return False

def get_placeholders_from_template(template_path):
    """
    Extracts Jinja2-style placeholders (e.g., {{ placeholder }}) from a .docx template.
    This requires the python-docx library.
    """
    import re
    from docx import Document

    try:
        doc = Document(template_path)
        placeholders = set()
        # Regex to find {{...}} patterns
        jinja_regex = re.compile(r'\{\{\s*(\w+)\s*\}\}')
        
        for para in doc.paragraphs:
            for match in jinja_regex.finditer(para.text):
                placeholders.add(match.group(1))
        
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        for match in jinja_regex.finditer(para.text):
                            placeholders.add(match.group(1))
                            
        return sorted(list(placeholders))
    except Exception:
        # Return a default list if template can't be read
        return ["beneficiar", "titlu", "cf", "contract"]