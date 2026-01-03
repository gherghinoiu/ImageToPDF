# app/dynamic_generator_logic.py

import os
from io import BytesIO
import zipfile
from datetime import datetime
from docxtpl import DocxTemplate, RichText
import traceback

from .mapping_logic import load_mapping, get_placeholders_from_templates
from .template_logic import get_template_path

def _prepare_context(mapping_name, data_text):
    """Helper function to parse data and build the template context."""
    try:
        mapping_data = load_mapping(mapping_name)
        if not mapping_data:
            raise ValueError(f"Mapping '{mapping_name}' could not be found.")
        
        placeholder_mappings = mapping_data.get('__mappings__', {})
        excel_headers = mapping_data.get('__excel_headers__', [])
        template_files = mapping_data.get('__templates__', [])
        
        if not all([excel_headers, template_files]):
            raise ValueError(f"The mapping '{mapping_name}' is incomplete. It must have headers and at least one template.")
        
        # Get ALL placeholders from the associated template files
        template_paths = [get_template_path(t) for t in template_files]
        
        # Verify all template files exist
        missing_templates = []
        for i, path in enumerate(template_paths):
            if not os.path.exists(path):
                missing_templates.append(template_files[i])
        
        if missing_templates:
            raise FileNotFoundError(f"Missing template files: {', '.join(missing_templates)}")
        
        all_placeholders = get_placeholders_from_templates(template_paths)
        
        # Parse the user's pasted data
        pasted_values = data_text.strip().split('\t')
        num_headers = len(excel_headers)
        
        if len(pasted_values) < num_headers:
            pasted_values.extend([''] * (num_headers - len(pasted_values)))
        
        data_row_dict = dict(zip(excel_headers, pasted_values[:num_headers]))
        
        # Build the context, ensuring every placeholder has a value
        context = {'date': datetime.now().strftime("%Y-%m-%d")}
        
        # Define our RichText styles for different warnings
        rt_no_data = RichText('[No data available]', bold=True, color='FF0000')
        rt_no_mapping = RichText('[Placeholder has no mapping]', bold=True, color='FFA500')
        
        unmapped_placeholders = []
        empty_values = []
        
        for placeholder in all_placeholders:
            if placeholder in placeholder_mappings:
                column_name = placeholder_mappings[placeholder]
                value = data_row_dict.get(column_name)
                
                if not value or value.isspace():
                    context[placeholder] = rt_no_data
                    empty_values.append(f"{placeholder} (mapped to '{column_name}')")
                else:
                    context[placeholder] = value
            else:
                context[placeholder] = rt_no_mapping
                unmapped_placeholders.append(placeholder)
        
        # Log warnings for debugging
        if unmapped_placeholders:
            print(f"WARNING: Unmapped placeholders found: {unmapped_placeholders}")
        if empty_values:
            print(f"WARNING: Empty values for: {empty_values}")
        
        return context, mapping_data
        
    except Exception as e:
        print(f"ERROR in _prepare_context: {str(e)}")
        print(traceback.format_exc())
        raise ValueError(f"Error preparing context: {e}")

def generate_single_dynamic_document(context, template_filename):
    """Generates a single .docx file from a given template and context."""
    try:
        template_path = get_template_path(template_filename)
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"The required template '{template_filename}' could not be found at: {template_path}")
        
        print(f"\n{'='*60}")
        print(f"GENERATING: {template_filename}")
        print(f"{'='*60}")
        print(f"Template path: {template_path}")
        print(f"Context keys: {list(context.keys())}")
        
        # 🆕 DON'T fix placeholders - use original template
        # The split placeholder issue might not be the actual problem
        
        print(f"\n🔄 Rendering template with context...")
        doc = DocxTemplate(template_path)
        
        try:
            doc.render(context)
            print(f"✅ Rendering completed successfully")
        except Exception as render_error:
            print(f"❌ RENDERING FAILED!")
            print(f"   Error: {render_error}")
            
            # Try to identify which placeholder is causing the issue
            print(f"\n🔍 Testing individual placeholders:")
            for key, value in context.items():
                try:
                    test_doc = DocxTemplate(template_path)
                    test_doc.render({key: value})
                    print(f"   ✅ {key}: OK")
                except Exception as e:
                    print(f"   ❌ {key}: FAILED - {str(e)[:60]}")
            
            raise render_error
        
        file_stream = BytesIO()
        doc.save(file_stream)
        file_stream.seek(0)
        
        output_filename = f"Generated_{os.path.splitext(template_filename)[0]}.docx"
        
        # SAVE TO DISK
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        debug_folder = os.path.join(project_root, 'generated_docs')
        os.makedirs(debug_folder, exist_ok=True)
        
        debug_path = os.path.join(debug_folder, output_filename)
        
        with open(debug_path, 'wb') as f:
            f.write(file_stream.getvalue())
        
        print(f"\n✅ Saved to: {debug_path}")
        print(f"✅ File size: {os.path.getsize(debug_path)} bytes")
        print(f"{'='*60}\n")
        
        file_stream.seek(0)
        return file_stream, output_filename
        
    except Exception as e:
        error_msg = f"Error generating '{template_filename}': {str(e)}"
        print(f"\n❌ ERROR: {error_msg}")
        import traceback
        print(traceback.format_exc())
        raise RuntimeError(error_msg)



def generate_dynamic_zip_archive(context, mapping_data, mapping_name):
    """Generates a zip archive containing all documents from the mapping."""
    template_files = mapping_data.get('__templates__', [])
    if not template_files:
        raise ValueError("The mapping does not contain any associated templates.")
    
    zip_stream = BytesIO()
    errors = []
    success_count = 0
    
    with zipfile.ZipFile(zip_stream, 'w', zipfile.ZIP_DEFLATED) as zf:
        for template_filename in template_files:
            try:
                doc_stream, filename = generate_single_dynamic_document(context, template_filename)
                zf.writestr(filename, doc_stream.getvalue())
                success_count += 1
            except Exception as e:
                error_text = f"Could not generate {template_filename}:\n{str(e)}\n{traceback.format_exc()}"
                print(error_text)
                errors.append(f"{template_filename}: {str(e)}")
                zf.writestr(f"ERROR_{template_filename}.txt", error_text)
        
        # Add a summary file
        summary = f"Archive: {mapping_name}\n"
        summary += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        summary += f"Success: {success_count}/{len(template_files)} documents\n"
        if errors:
            summary += "\nErrors:\n" + "\n".join(errors)
        zf.writestr("_generation_summary.txt", summary)
    
    zip_stream.seek(0)
    output_filename = f"Document_Archive_{mapping_name}.zip"
    return zip_stream, output_filename

def fix_split_placeholders(doc_path):
    """
    Fix placeholders split across runs WITHOUT breaking Jinja2 syntax.
    """
    from docx import Document
    import re
    import os
    
    doc = Document(doc_path)
    
    def merge_runs_in_paragraph(paragraph):
        """Safely merge runs while preserving placeholder integrity"""
        if not paragraph.runs:
            return
        
        full_text = paragraph.text
        
        # Only fix if there are placeholders AND they might be split
        if '{{' in full_text and '}}' in full_text:
            # Check if placeholders are actually split across runs
            placeholders = re.findall(r'\{\{[^}]+\}\}', full_text)
            
            if placeholders:
                # Check if ANY placeholder is split
                is_split = False
                for placeholder in placeholders:
                    # Check each run individually
                    found_complete = False
                    for run in paragraph.runs:
                        if placeholder in run.text:
                            found_complete = True
                            break
                    
                    if not found_complete:
                        is_split = True
                        break
                
                if is_split:
                    # Clear runs and recreate with full text
                    # Keep the formatting of the first run
                    first_run_font = paragraph.runs[0].font if paragraph.runs else None
                    
                    # Clear all runs
                    for _ in range(len(paragraph.runs)):
                        paragraph._element.remove(paragraph.runs[0]._element)
                    
                    # Add new run with full text
                    new_run = paragraph.add_run(full_text)
                    
                    # Restore font formatting if available
                    if first_run_font:
                        new_run.font.name = first_run_font.name
                        new_run.font.size = first_run_font.size
                        new_run.font.bold = first_run_font.bold
                        new_run.font.italic = first_run_font.italic
    
    # Fix paragraphs
    for para in doc.paragraphs:
        merge_runs_in_paragraph(para)
    
    # Fix table cells
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    merge_runs_in_paragraph(para)
    
    # Save with a different name
    base_name = os.path.basename(doc_path)
    dir_name = os.path.dirname(doc_path)
    fixed_name = base_name.replace('.docx', '_FIXED.docx')
    fixed_path = os.path.join(dir_name, fixed_name)
    
    doc.save(fixed_path)
    print(f"✅ Fixed template saved to: {fixed_path}")
    
    return fixed_path


