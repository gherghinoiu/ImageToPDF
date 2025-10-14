import os
import json
from flask import flash
import re
from docx import Document

# Define the path to the folder where mappings will be stored.
MAPPINGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mappings')
os.makedirs(MAPPINGS_DIR, exist_ok=True) # Ensure the directory exists

def get_mapping_filepath(mapping_name):
    """Generates a clean, safe filename for a mapping."""
    clean_name = "".join(c for c in mapping_name if c.isalnum() or c in (' ', '_', '-')).rstrip()
    return os.path.join(MAPPINGS_DIR, f"{clean_name}.json")

def save_mapping(mapping_name, mapping_data):
    """Saves a mapping dictionary to a JSON file."""
    if not mapping_name:
        flash("Mapping name cannot be empty.", "danger")
        return False
    
    # --- MODIFIED: Check for a list of templates ---
    if '__templates__' not in mapping_data or not mapping_data['__templates__']:
        flash("At least one template must be selected to save a mapping.", "danger")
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
            mappings.append(filename[:-5])
    return sorted(mappings)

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

# --- MODIFIED: This function now accepts a list of paths ---
def get_placeholders_from_templates(template_paths):
    """
    Extracts all unique Jinja2-style placeholders from a list of .docx templates.
    """
    placeholders = set()
    jinja_regex = re.compile(r'\{\{\s*(\w+)\s*\}\}')
    
    for template_path in template_paths:
        try:
            doc = Document(template_path)
            
            for para in doc.paragraphs:
                for match in jinja_regex.finditer(para.text):
                    placeholders.add(match.group(1))
            
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            for match in jinja_regex.finditer(para.text):
                                placeholders.add(match.group(1))
        except Exception as e:
            # If one template fails, we can note it and continue with others
            print(f"Could not read placeholders from {os.path.basename(template_path)}: {e}")
            
    return sorted(list(placeholders))