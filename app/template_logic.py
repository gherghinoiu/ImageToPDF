import os
from flask import flash
from werkzeug.utils import secure_filename

# Define the path to the folder where user-uploaded templates will be stored.
TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'user_templates')
os.makedirs(TEMPLATES_DIR, exist_ok=True) # Ensure the directory exists

def allowed_file(filename):
    """Checks if the uploaded file is a .docx file."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'docx'}

def save_template(file):
    """Saves an uploaded .docx template file."""
    if not file or file.filename == '':
        flash("No file selected.", "danger")
        return False
        
    if allowed_file(file.filename):
        # Secure the filename to prevent any malicious naming
        filename = secure_filename(file.filename)
        filepath = os.path.join(TEMPLATES_DIR, filename)
        
        if os.path.exists(filepath):
            flash(f"A template with the name '{filename}' already exists.", "warning")
            return False
            
        try:
            file.save(filepath)
            flash(f"Template '{filename}' uploaded successfully!", "success")
            return True
        except Exception as e:
            flash(f"Error saving template: {e}", "danger")
            return False
    else:
        flash("Invalid file type. Please upload a .docx file.", "danger")
        return False

def load_all_templates():
    """Returns a list of all uploaded template filenames."""
    templates = []
    for filename in os.listdir(TEMPLATES_DIR):
        if filename.endswith(".docx"):
            templates.append(filename)
    return sorted(templates)

def delete_template(filename):
    """Deletes a template file."""
    # Sanitize filename one more time before deleting
    filename = secure_filename(filename)
    filepath = os.path.join(TEMPLATES_DIR, filename)
    
    if os.path.exists(filepath):
        try:
            os.remove(filepath)
            flash(f"Template '{filename}' deleted.", "success")
            return True
        except Exception as e:
            flash(f"Error deleting template: {e}", "danger")
            return False
    else:
        flash("Template not found.", "warning")
        return False

def get_template_path(filename):
    """Returns the full path to a given template file."""
    return os.path.join(TEMPLATES_DIR, secure_filename(filename))