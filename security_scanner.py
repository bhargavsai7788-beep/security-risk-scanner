import os
import sys
import json
import configparser
from openai import OpenAI

# --- CONFIGURATION LOADING ---

CONFIG_FILE = 'scanner_config.ini'

def load_config():
    """Loads configuration from the ini file."""
    config = configparser.ConfigParser()
    if not os.path.exists(CONFIG_FILE):
        print(f"Error: Configuration file '{CONFIG_FILE}' not found.")
        print("Please create it with [General] and [Filters] sections.")
        sys.exit(1)
    
    config.read(CONFIG_FILE)
    return config

# Load settings immediately
config = load_config()

# Extract values from config
try:
    PROJECT_PATH = config['General']['project_path']
    MODEL_NAME = config['General']['model_name']
    LOCAL_LLM_URL = config['LLM']['api_url']
    API_KEY = config['LLM']['api_key']
    
    # specific parsing for lists
    DIRS_TO_IGNORE = {d.strip() for d in config['Filters']['ignore_dirs'].split(',')}
    CODE_EXTENSIONS = {e.strip() for e in config['Filters']['extensions'].split(',')}
except KeyError as e:
    print(f"Error: Missing key {e} in {CONFIG_FILE}")
    sys.exit(1)

# Check for python-docx library
try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
except ImportError:
    print("Error: The 'python-docx' library is required to generate Word documents.")
    print("Please install it by running: pip install python-docx")
    sys.exit(1)

# ---------------------

def get_local_llm_client():
    """Initializes the client pointing to the local server."""
    try:
        client = OpenAI(
            base_url=LOCAL_LLM_URL,
            api_key=API_KEY
        )
        return client
    except Exception as e:
        print(f"Error initializing LLM client: {e}")
        sys.exit(1)

def read_file_content(filepath):
    """Reads the content of a file safely."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"

def get_next_version_filename(base_name):
    """Checks for existing reports and returns the next version filename."""
    major = 1
    minor = 1
    while True:
        filename = f"{base_name}_v{major}.{minor}.docx"
        if not os.path.exists(filename):
            return filename, f"{major}.{minor}"
        minor += 1

def analyze_code_segment(client, filename, code_content):
    """Sends the code to the local Llama model for security analysis."""
    
    system_prompt = """
    You are a Senior Application Security Engineer. 
    Your task is to review the provided source code for security vulnerabilities.
    
    Return the output ONLY as a JSON array of objects with the following keys:
    - "name": The name of the vulnerability.
    - "severity": "Low", "Medium", "High", or "Critical".
    - "description": A brief explanation of the issue (max 2 sentences).
    - "remediation": Actionable steps to fix it (max 2 sentences).

    Example response:
    [
        {"name": "Hardcoded Secret", "severity": "High", "description": "API key found.", "remediation": "Use env vars."}
    ]

    If no vulnerabilities are found, return an empty array: []
    Do NOT return any markdown formatting (like ```json). Just return the raw JSON string.
    """

    user_prompt = f"Analyze the following file: {filename}\n\n{code_content}"

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error analyzing {filename}: {str(e)}"

def generate_report():
    """Main function to scan directory based on config file."""
    
    target_dir = os.path.abspath(PROJECT_PATH)
    
    if not os.path.exists(target_dir):
        print(f"Error: Directory specified in config not found: {target_dir}")
        return

    # Extract project name
    project_name = os.path.basename(os.path.normpath(target_dir))
    if not project_name:
        project_name = "Project" 
        
    base_filename = f"{project_name}_security_report"
    output_file, version_num = get_next_version_filename(base_filename)
    
    print(f"--- Starting Security Assessment ---")
    print(f"--- Target: {target_dir} ---")
    print(f"--- Model: {MODEL_NAME} ---")
    print(f"--- Output: {output_file} ---")
    
    client = get_local_llm_client()
    
    doc = Document()
    title = doc.add_heading(f'Security Risk Assessment Report (v{version_num})', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph(f"Project Name: {project_name}")
    doc.add_paragraph(f"Project Path: {target_dir}")
    doc.add_paragraph(f"Scanner Model: {MODEL_NAME}")
    doc.add_paragraph("-" * 50)

    files_analyzed = 0

    for root, dirs, files in os.walk(target_dir):
        # Modify dirs in-place to skip ignored directories
        dirs[:] = [d for d in dirs if d not in DIRS_TO_IGNORE]

        for file in files:
            _, ext = os.path.splitext(file)
            if ext in CODE_EXTENSIONS:
                filepath = os.path.join(root, file)
                relative_path = os.path.relpath(filepath, target_dir)
                
                print(f"Analyzing: {relative_path}...")
                
                content = read_file_content(filepath)
                if not content.strip():
                    continue
                
                if len(content) > 20000:
                    doc.add_heading(f"File: {relative_path}", level=1)
                    doc.add_paragraph("Skipped: File too large for context window.")
                    continue

                # Get Analysis from LLM
                analysis_text = analyze_code_segment(client, relative_path, content)
                
                doc.add_heading(f"File: {relative_path}", level=1)

                try:
                    # Robust cleanup of markdown
                    clean_json = analysis_text.replace("```json", "").replace("```", "").strip()
                    
                    if not clean_json:
                        vulnerabilities = []
                    else:
                        vulnerabilities = json.loads(clean_json)

                    if not isinstance(vulnerabilities, list) or not vulnerabilities:
                        doc.add_paragraph("No obvious vulnerabilities found.")
                    else:
                        # Create Table with 5 columns
                        table = doc.add_table(rows=1, cols=5)
                        table.style = 'Table Grid' 
                        
                        hdr_cells = table.rows[0].cells
                        hdr_cells[0].text = 'S.No.'
                        hdr_cells[1].text = 'Vulnerability'
                        hdr_cells[2].text = 'Severity'
                        hdr_cells[3].text = 'Description'
                        hdr_cells[4].text = 'Remediation'
                        
                        for cell in hdr_cells:
                            for paragraph in cell.paragraphs:
                                for run in paragraph.runs:
                                    run.font.bold = True

                        for i, vuln in enumerate(vulnerabilities, 1):
                            row_cells = table.add_row().cells
                            row_cells[0].text = str(i)
                            row_cells[1].text = str(vuln.get('name', 'N/A'))
                            row_cells[2].text = str(vuln.get('severity', 'N/A'))
                            row_cells[3].text = str(vuln.get('description', 'N/A'))
                            row_cells[4].text = str(vuln.get('remediation', 'N/A'))

                except json.JSONDecodeError:
                    doc.add_paragraph("Raw Analysis (Format Error):")
                    doc.add_paragraph(analysis_text)
                except Exception as e:
                    doc.add_paragraph(f"Error processing results: {str(e)}")
                
                files_analyzed += 1
                doc.add_paragraph("")

    try:
        doc.save(output_file)
        print(f"\n--- Scan Complete ---")
        print(f"Files Analyzed: {files_analyzed}")
        print(f"Report generated at: {output_file}")
    except PermissionError:
        print(f"\nError: Could not save '{output_file}'. Is the file already open in Word?")

if __name__ == "__main__":
    generate_report()