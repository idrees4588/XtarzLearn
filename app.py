
from flask import Flask, render_template, request, jsonify
from study_assistant import StudyAssistant
import traceback  # Add this to your imports at the top
import os
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from datetime import datetime
import requests
import json
import io
from flask import redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import google.generativeai as genai
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import PyPDF2
import docx

# Load prompts from JSON file
with open("prompts.json", "r", encoding="utf-8") as f:
    PROMPTS = json.load(f)

# Load environment variables
load_dotenv()

# Database configuration
db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")  # Required for sessions

# Database setup
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# Create tables (run once)
with app.app_context():
    db.create_all()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Login route
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash("Login successful!", "success")
            return redirect(url_for('index'))
        else:
            flash("Invalid username or password.", "danger")
    return render_template('login.html')

# Logout route
@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('index'))

# Registration route
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
        else:
            new_user = User(username=username, email=email)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for('login'))
    return render_template('register.html')

# Configure upload settings
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'docx', 'doc'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Configure Gemini API for proposals
GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")
if GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        proposal_model = genai.GenerativeModel('gemini-2.0-flash-exp')
        print("✅ Gemini API configured for proposals!")
    except Exception as e:
        print(f"❌ Error configuring Gemini API: {str(e)}")
        proposal_model = None
else:
    print("⚠️ GOOGLE_API_KEY not found - proposal features will use fallback")
    proposal_model = None




def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(file_stream):
    try:
        pdf_reader = PyPDF2.PdfReader(file_stream)
        text = ''
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        return f"[Error extracting PDF text: {e}]"


def extract_text_from_docx(file_path):
    try:
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        return f"[Error extracting DOCX text: {e}]"


# Proposal templates
PROPOSAL_TEMPLATES = {
    "business": {
        "id": "business",
        "name": "Business Proposal",
        "description": "Professional business proposal template for partnerships, services, or products",
        "structure": """
        1. Executive Summary
        2. Company Background
        3. Problem Statement
        4. Proposed Solution
        5. Implementation Plan
        6. Timeline
        7. Budget and Pricing
        8. Benefits and ROI
        9. Conclusion and Next Steps
        """
    },
    "research": {
        "id": "research",
        "name": "Research Proposal",
        "description": "Academic research proposal template for studies and investigations",
        "structure": """
        1. Title and Abstract
        2. Introduction and Background
        3. Literature Review
        4. Research Questions and Objectives
        5. Methodology
        6. Expected Outcomes
        7. Timeline and Milestones
        8. Budget and Resources
        9. References
        """
    },
    "project": {
        "id": "project",
        "name": "Project Proposal",
        "description": "General project proposal template for various initiatives",
        "structure": """
        1. Project Overview
        2. Objectives and Goals
        3. Scope and Deliverables
        4. Methodology and Approach
        5. Resource Requirements
        6. Timeline and Phases
        7. Risk Assessment
        8. Success Metrics
        9. Conclusion
        """
    },
    "grant": {
        "id": "grant",
        "name": "Grant Proposal",
        "description": "Grant funding proposal template for organizations and researchers",
        "structure": """
        1. Executive Summary
        2. Statement of Need
        3. Project Description
        4. Goals and Objectives
        5. Methodology
        6. Evaluation Plan
        7. Budget Justification
        8. Organizational Capacity
        9. Sustainability Plan
        """
    },
    "marketing": {
        "id": "marketing",
        "name": "Marketing Proposal",
        "description": "Marketing campaign proposal template for promotional activities",
        "structure": """
        1. Campaign Overview
        2. Target Audience Analysis
        3. Marketing Objectives
        4. Strategy and Tactics
        5. Creative Concepts
        6. Media Plan and Budget
        7. Timeline and Milestones
        8. Performance Metrics
        9. Expected Results
        """
    }
}

# Proposal generation functions
def generate_proposal_with_gemini(template, topic, additional_requirements=""):
    """Generate proposal using Gemini API"""
    if not proposal_model:
        # Fallback if Gemini API not available
        return f"""
# {template['name']}: {topic}

## Executive Summary
This proposal outlines a comprehensive approach to {topic} using the {template['name'].lower()} framework.

## Detailed Proposal

{template['structure']}

## Topic-Specific Content
Based on the topic "{topic}", this proposal addresses the key requirements and objectives.

Additional Requirements: {additional_requirements or 'None specified'}

## Conclusion
This proposal provides a structured approach to achieving the objectives outlined for {topic}.

---
Generated using {template['name']} template
"""
    
    try:
        prompt = f"""
        Create a comprehensive and professional proposal using the following template structure for the topic: "{topic}"

        Template: {template['name']}
        Description: {template['description']}
        
        Structure to follow:
        {template['structure']}
        
        Topic: {topic}
        
        Additional Requirements: {additional_requirements or "None"}
        
        Please write a detailed, well-structured proposal that follows the template structure exactly. 
        Each section should be thoroughly developed with relevant content for the given topic.
        The proposal should be professional, persuasive, and comprehensive.
        Use proper formatting with clear headings and subheadings.
        """
        
        response = proposal_model.generate_content(prompt)
        return response.text if response.text else "Failed to generate proposal content"
        
    except Exception as e:
        print(f"Error generating proposal with Gemini: {str(e)}")
        # Return fallback content
        return f"""
# {template['name']}: {topic}

## Executive Summary
This proposal outlines a comprehensive approach to {topic} using the {template['name'].lower()} framework.

## Detailed Proposal

{template['structure']}

## Topic-Specific Content
Based on the topic "{topic}", this proposal addresses the key requirements and objectives.

Additional Requirements: {additional_requirements or 'None specified'}

## Conclusion
This proposal provides a structured approach to achieving the objectives outlined for {topic}.

---
Generated using {template['name']} template
"""

def extract_text_from_pdf(pdf_file):
    """Extract text content from uploaded PDF file"""
    try:
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        raise Exception(f"Error reading PDF: {str(e)}")

def generate_pdf_proposal(content, filename="proposal.pdf"):
    """Generate a PDF file from proposal content"""
    try:
        # Create a BytesIO buffer to store the PDF
        buffer = io.BytesIO()
        
        # Create the PDF document
        doc = SimpleDocTemplate(buffer, pagesize=letter, 
                              rightMargin=72, leftMargin=72, 
                              topMargin=72, bottomMargin=18)
        
        # Get styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            alignment=1  # Center alignment
        )
        
        # Build the content
        story = []
        
        # Split content into paragraphs
        paragraphs = content.split('\n\n')
        
        for i, para in enumerate(paragraphs):
            if para.strip():
                if i == 0 or para.strip().startswith('#'):
                    # Title or heading
                    clean_para = para.replace('#', '').strip()
                    story.append(Paragraph(clean_para, title_style))
                else:
                    # Regular paragraph
                    story.append(Paragraph(clean_para.strip(), styles['Normal']))
                story.append(Spacer(1, 12))
        
        # Build the PDF
        doc.build(story)
        
        # Get the value of the BytesIO buffer
        buffer.seek(0)
        return buffer
        
    except Exception as e:
        raise Exception(f"Error generating PDF: {str(e)}")

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Initialize Study Assistant
try:
    assistant = StudyAssistant()
    print("✅ Study Assistant initialized successfully!")
except Exception as e:
    print(f"❌ Error initializing Study Assistant: {str(e)}")
    assistant = None

# Proposal generation functions
def generate_proposal_with_gemini(template, topic, additional_requirements=""):
    """Generate proposal using Gemini API"""
    if not proposal_model:
        # Fallback if Gemini API not available
        return f"""
# {template['name']}: {topic}

## Executive Summary
This proposal outlines a comprehensive approach to {topic} using the {template['name'].lower()} framework.

## Detailed Proposal

{template['structure']}

## Topic-Specific Content
Based on the topic "{topic}", this proposal addresses the key requirements and objectives.

Additional Requirements: {additional_requirements or 'None specified'}

## Conclusion
This proposal provides a structured approach to achieving the objectives outlined for {topic}.

---
Generated using {template['name']} template
"""
    
    try:
        prompt = f"""
        Create a comprehensive and professional proposal using the following template structure for the topic: "{topic}"

        Template: {template['name']}
        Description: {template['description']}
        
        Structure to follow:
        {template['structure']}
        
        Topic: {topic}
        
        Additional Requirements: {additional_requirements or "None"}
        
        Please write a detailed, well-structured proposal that follows the template structure exactly. 
        Each section should be thoroughly developed with relevant content for the given topic.
        The proposal should be professional, persuasive, and comprehensive.
        Use proper formatting with clear headings and subheadings.
        """
        
        response = proposal_model.generate_content(prompt)
        return response.text if response.text else "Failed to generate proposal content"
        
    except Exception as e:
        print(f"Error generating proposal with Gemini: {str(e)}")
        # Return fallback content
        return f"""
# {template['name']}: {topic}

## Executive Summary
This proposal outlines a comprehensive approach to {topic} using the {template['name'].lower()} framework.

## Detailed Proposal

{template['structure']}

## Topic-Specific Content
Based on the topic "{topic}", this proposal addresses the key requirements and objectives.

Additional Requirements: {additional_requirements or 'None specified'}

## Conclusion
This proposal provides a structured approach to achieving the objectives outlined for {topic}.

---
Generated using {template['name']} template
"""

def extract_text_from_pdf(pdf_file):
    """Extract text content from uploaded PDF file"""
    try:
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        raise Exception(f"Error reading PDF: {str(e)}")

def generate_pdf_proposal(content, filename="proposal.pdf"):
    """Generate a PDF file from proposal content"""
    try:
        # Create a BytesIO buffer to store the PDF
        buffer = io.BytesIO()
        
        # Create the PDF document
        doc = SimpleDocTemplate(buffer, pagesize=letter, 
                              rightMargin=72, leftMargin=72, 
                              topMargin=72, bottomMargin=18)
        
        # Get styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            alignment=1  # Center alignment
        )
        
        # Build the content
        story = []
        
        # Split content into paragraphs
        paragraphs = content.split('\n\n')
        
        for i, para in enumerate(paragraphs):
            if para.strip():
                if i == 0 or para.strip().startswith('#'):
                    # Title or heading
                    clean_para = para.replace('#', '').strip()
                    story.append(Paragraph(clean_para, title_style))
                else:
                    # Regular paragraph
                    story.append(Paragraph(para.strip(), styles['Normal']))
                story.append(Spacer(1, 12))
        
        # Build the PDF
        doc.build(story)
        
        # Get the value of the BytesIO buffer
        buffer.seek(0)
        return buffer
        
    except Exception as e:
        raise Exception(f"Error generating PDF: {str(e)}")

@app.route('/')
@login_required
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/study-guide')
@login_required
def study_guide_page():
    return render_template('study_guide_page.html')

@app.route('/practice-questions')
@login_required
def practice_questions_page():
    return render_template('practice_questions_page.html')

@app.route('/explain-topic')
@login_required
def explain_topic_page():
    return render_template('explain_topic_page.html')

@app.route('/summarize')
@login_required
def summarize_page():
    return render_template('summarize_page.html')

@app.route('/assignment-input')
@login_required
def assignment_input_page():
    return render_template('assignment_input_page.html')

@app.route('/proposal')
@login_required
def proposal_page():
    return render_template('proposal_page.html')

@app.route('/submit_proposal', methods=['POST'])
def submit_proposal():
    """Handle proposal form submission"""
    if not assistant:
        return jsonify({'error': 'Study Assistant not available'}), 500
    try:
        proposal_title = request.form.get('proposal_title', '')
        proposal_details = request.form.get('proposal_details', '')
        generation_option = request.form.get('generation_option', 'auto')
        template_content = ''
        # Handle template upload if provided and generation_option is 'template'
        if generation_option == 'template' and 'proposal_template' in request.files:
            file = request.files['proposal_template']
            if file and file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                ext = filename.rsplit('.', 1)[-1].lower()
                try:
                    if ext == 'txt':
                        with open(file_path, 'r', encoding='utf-8') as f:
                            template_content = f.read()
                    elif ext == 'docx':
                        import docx
                        doc = docx.Document(file_path)
                        template_content = '\n'.join([p.text for p in doc.paragraphs])
                    elif ext == 'pdf':
                        import PyPDF2
                        with open(file_path, 'rb') as f:
                            reader = PyPDF2.PdfReader(f)
                            template_content = '\n'.join([page.extract_text() or '' for page in reader.pages])
                    else:
                        # fallback for .doc or unknown
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            template_content = f.read()
                except Exception as e:
                    template_content = f"Error reading template file: {str(e)}"
            else:
                template_content = ''
        else:
            template_content = ''
            generation_option = 'auto'
        if not proposal_title or not proposal_details:
            return jsonify({'error': 'Proposal title and details are required'}), 400
        # Generate proposal
        result = assistant.generate_proposal(
            proposal_title=proposal_title,
            proposal_details=proposal_details,
            generation_option=generation_option,
            template_content=template_content
        )
        return jsonify({
            'success': True,
            'proposal_title': proposal_title,
            'result': result
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/create_guide', methods=['POST'])
def create_guide():
    """Create a study guide"""
    if not assistant:
        return jsonify({'error': 'Study Assistant not available'}), 500
    
    try:
        data = request.get_json()
        topic = data.get('topic', '')
        level = data.get('level', 'intermediate')
        focus_areas = data.get('focus_areas', '')
        
        if not topic:
            return jsonify({'error': 'Topic is required'}), 400
        
        guide = assistant.create_study_guide(topic, level, focus_areas if focus_areas else None)
        return jsonify({'guide': guide})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/generate_questions', methods=['POST'])
def generate_questions():
    """Generate practice questions"""
    if not assistant:
        return jsonify({'error': 'Study Assistant not available'}), 500
    
    try:
        data = request.get_json()
        topic = data.get('topic', '')
        num_questions = int(data.get('num_questions', 5))
        # Validate and filter question types
        allowed_types = {'multiple_choice', 'true_false', 'short_answer', 'essay'}
        incoming_types = data.get('question_types', ['multiple_choice', 'true_false', 'short_answer'])
        if isinstance(incoming_types, list):
            question_types = [t for t in incoming_types if isinstance(t, str) and t in allowed_types]
        else:
            question_types = ['multiple_choice', 'true_false', 'short_answer']
        if not question_types:
            return jsonify({'error': 'Please select at least one valid question type.'}), 400
        if num_questions <= 0:
            return jsonify({'error': 'Number of questions must be a positive integer.'}), 400
        
        if not topic:
            return jsonify({'error': 'Topic is required'}), 400
        
        questions = assistant.generate_practice_questions(topic, num_questions, question_types)
        return jsonify({'questions': questions})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/explain_topic', methods=['POST'])
def explain_topic():
    """Explain a complex topic"""
    if not assistant:
        return jsonify({'error': 'Study Assistant not available'}), 500
    
    try:
        data = request.get_json()
        topic = data.get('topic', '')
        difficulty_level = data.get('difficulty_level', 'beginner')
        
        if not topic:
            return jsonify({'error': 'Topic is required'}), 400
        
        explanation = assistant.explain_complex_topic(topic, difficulty_level)
        return jsonify({'explanation': explanation})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/summarize_text', methods=['POST'])
def summarize_text():
    """Summarize text"""
    if not assistant:
        return jsonify({'error': 'Study Assistant not available'}), 500
    
    try:
        data = request.get_json()
        text = data.get('text', '')
        summary_type = data.get('summary_type', 'comprehensive')
        
        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        summary = assistant.summarize_text(text, summary_type)
        return jsonify({'summary': summary})
    except Exception as e:
        return jsonify({'error': str(e)}), 500



# Integrated Proposal API routes (no more proxy)
@app.route('/api/templates')
def get_proposal_templates():
    """Get all available proposal templates"""
    try:
        return jsonify(list(PROPOSAL_TEMPLATES.values()))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-proposal', methods=['POST'])
def generate_proposal_api():
    """Generate proposal using predefined template"""
    try:
        data = request.get_json()
        template_id = data.get('template_id')
        topic = data.get('topic')
        additional_requirements = data.get('additional_requirements', '')
        
        if not template_id or not topic:
            return jsonify({'error': 'template_id and topic are required'}), 400
        
        if template_id not in PROPOSAL_TEMPLATES:
            return jsonify({'error': 'Template not found'}), 404
        
        template = PROPOSAL_TEMPLATES[template_id]
        proposal = generate_proposal_with_gemini(template, topic, additional_requirements)
        
        return jsonify({
            'success': True,
            'template_used': template['name'],
            'topic': topic,
            'proposal': proposal,
            'template_structure': template['structure']
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-custom-proposal', methods=['POST'])
def generate_custom_proposal_api():
    """Generate proposal using custom template structure"""
    try:
        data = request.get_json()
        template_name = data.get('template_name')
        template_structure = data.get('template_structure')
        topic = data.get('topic')
        additional_requirements = data.get('additional_requirements', '')
        
        if not template_name or not template_structure or not topic:
            return jsonify({'error': 'template_name, template_structure, and topic are required'}), 400
        
        custom_template = {
            'name': template_name,
            'structure': template_structure
        }
        
        proposal = generate_proposal_with_gemini(custom_template, topic, additional_requirements)
        
        return jsonify({
            'success': True,
            'template_used': template_name,
            'topic': topic,
            'proposal': proposal,
            'custom_structure': template_structure
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/upload-pdf-template', methods=['POST'])
def upload_pdf_template_api():
    """Upload PDF template and generate proposal"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        topic = request.form.get('topic', '')
        additional_requirements = request.form.get('additional_requirements', '')
        
        if not topic:
            return jsonify({'error': 'Topic is required'}), 400
        
        if not file.filename.endswith('.pdf'):
            return jsonify({'error': 'Only PDF files are allowed'}), 400
        
        # Extract text from PDF
        pdf_content = file.read()
        pdf_file = io.BytesIO(pdf_content)
        extracted_text = extract_text_from_pdf(pdf_file)
        
        if not extracted_text.strip():
            return jsonify({'error': 'Could not extract text from PDF'}), 400
        
        # Generate proposal using PDF content
        if proposal_model:
            try:
                prompt = f"""
                Create a comprehensive and professional proposal using the following PDF template structure and content as a guide for the topic: "{topic}"

                Template Content Extracted from PDF:
                {extracted_text}
                
                Topic: {topic}
                
                Additional Requirements: {additional_requirements or "None"}
                
                Please write a detailed, well-structured proposal that follows the template structure and style from the PDF. 
                Each section should be thoroughly developed with relevant content for the given topic.
                The proposal should be professional, persuasive, and comprehensive.
                Use proper formatting with clear headings and subheadings.
                Maintain the same professional tone and structure as the template.
                """
                
                response = proposal_model.generate_content(prompt)
                proposal_text = response.text if response.text else "Failed to generate proposal content"
            except Exception as e:
                print(f"Error with Gemini API: {str(e)}")
                proposal_text = f"Proposal for {topic} based on uploaded PDF template.\n\nExtracted content: {extracted_text[:500]}..."
        else:
            proposal_text = f"Proposal for {topic} based on uploaded PDF template.\n\nExtracted content: {extracted_text[:500]}..."
        
        # Generate PDF
        try:
            pdf_buffer = generate_pdf_proposal(proposal_text)
            output_filename = f"proposal_{topic.replace(' ', '_')[:20]}.pdf"
            output_path = os.path.join(app.config['UPLOAD_FOLDER'], output_filename)
            
            with open(output_path, 'wb') as f:
                f.write(pdf_buffer.getvalue())
        except Exception as e:
            print(f"Error generating PDF: {str(e)}")
            output_filename = None
        
        return jsonify({
            'success': True,
            'message': 'Proposal generated successfully',
            'template_source': file.filename,
            'topic': topic,
            'proposal_text': proposal_text,
            'pdf_filename': output_filename,
            'download_url': f"/api/download-pdf/{output_filename}" if output_filename else None
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/download-pdf/<filename>')
def download_pdf_api(filename):
    """Download generated PDF proposal"""
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'PDF file not found'}), 404
        
        with open(file_path, 'rb') as f:
            content = f.read()
        
        return content, 200, {'Content-Type': 'application/pdf', 'Content-Disposition': f'attachment; filename={filename}'}
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def extract_text_from_doc(doc_file_path):
    """Extract text content from a DOCX or DOC file"""
    try:
        if doc_file_path.lower().endswith('.docx'):
            doc_obj = docx.Document(doc_file_path)
            return '\n'.join([p.text for p in doc_obj.paragraphs])
        elif doc_file_path.lower().endswith('.doc'):
            return "[.doc file detected. Please convert to .docx for better extraction support.]"
        else:
            return ""
    except Exception as e:
        return f"Error reading {doc_file_path}: {str(e)}"
    
@app.route('/api/generate-file', methods=['POST'])
def generate_file():
    try:
        data = request.json
        if not data or 'content' not in data or 'format' not in data:
            return jsonify({'error': 'Invalid request data'}), 400

        content = data['content']
        format_type = data['format'].lower()
        filename = secure_filename(data.get('filename', 'assignment'))

        if format_type == 'pdf':
            # Create PDF
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=letter,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18
            )
            
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                spaceAfter=30,
                alignment=1
            )
            
            story = []
            for para in content.split('\n\n'):
                if para.strip():
                    if para.strip().startswith('#'):
                        # Handle headers
                        level = len(para.split()[0])  # Count the number of #
                        text = para.lstrip('#').strip()
                        if level == 1:
                            story.append(Paragraph(text, title_style))
                        else:
                            story.append(Paragraph(text, styles['Heading%d' % min(level, 4)]))
                    else:
                        # Regular paragraph
                        story.append(Paragraph(para.strip(), styles['Normal']))
                story.append(Spacer(1, 12))
            
            doc.build(story)
            buffer.seek(0)
            mimetype = 'application/pdf'
            filename = f"{filename}.pdf"
            file_content = buffer.getvalue()
        elif format_type == 'docx':
            # Create DOCX
            doc = docx.Document()
            for para in content.split('\n\n'):
                if para.strip():
                    if para.strip().startswith('#'):
                        # Handle headers
                        level = len(para.split()[0])  # Count the number of #
                        text = para.lstrip('#').strip()
                        if level == 1:
                            doc.add_heading(text, level=0)  # Title
                        else:
                            doc.add_heading(text, level=min(level, 9))
                    else:
                        # Regular paragraph
                        doc.add_paragraph(para.strip())
            
            buffer = io.BytesIO()
            doc.save(buffer)
            buffer.seek(0)
            mimetype = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            filename = f"{filename}.docx"
            file_content = buffer.getvalue()
        else:
            return jsonify({'error': 'Unsupported format'}), 400

        return file_content, 200, {
            'Content-Type': mimetype,
            'Content-Disposition': f'attachment; filename={filename}'
        }

    except Exception as e:
        print(f"Error generating file: {str(e)}")
        return jsonify({'error': str(e)}), 500
    


# Word count enforcement helper
def enforce_word_count(text, length_value, length_type='words'):
    words = text.split()
    try:
        length_value = int(length_value)
    except (TypeError, ValueError):
        # Invalid length_value, skip enforcing
        return text

    if length_type == 'pages':
        # Approximate 250 words per page
        max_words = length_value * 250
    else:
        max_words = length_value

    if len(words) > max_words:
        return ' '.join(words[:max_words])
    elif len(words) < max_words:
        # Pad with placeholders if shorter (optional)
        return text + ' ' + ' '.join(['[extra]' for _ in range(max_words - len(words))])
    return text


@app.route('/submit_assignment', methods=['POST'])
def submit_assignment():
    response = {
        'success': False,
        'error': None,
        'debug': {}
    }
    
    try:
        # Verify API key first
        if not os.getenv('GOOGLE_API_KEY'):
            raise ValueError("Google API key not configured")
        
        genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))

        # Get form data
        form = request.form
        files = request.files

        # Validate required fields
        required_fields = {
            'assignment_name': form.get('assignment_name', '').strip(),
            'subject_area': form.get('subject_area', '').strip(),
            'assignment_type': form.get('assignment_type', '').strip(),
            'details': form.get('details', '').strip()
        }
        
        for field, value in required_fields.items():
            if not value:
                response['error'] = f"{field.replace('_', ' ').title()} is required"
                return jsonify(response), 400

        # Process all parameters
        params = {
            'academic_level': form.get('academic_level', 'Undergraduate'),
            'length_type': form.get('length_type', 'words'),
            'word_count': form.get('word_count', '1000').strip(),
            'citation_style': form.get('citation_style', 'APA'),
            'output_format': 'Report',  # Default as per frontend
            'include_outline': form.get('include_outline', 'false') == 'true',
            'include_references': form.get('include_references', 'false') == 'true',
            'include_appendices': form.get('include_appendices', 'false') == 'true',
            'student_name': form.get('student_name', '').strip(),
            'student_id': form.get('student_id', '').strip(),
            'university': form.get('university', '').strip(),
            'course': form.get('course', '').strip(),
            'instructor': form.get('instructor', '').strip(),
            'submission_date': form.get('submission_date', ''),
           'semester': ''  # Not in frontend but in prompt
        }

        # Process file uploads
        reference_content = ""
        if 'reference_files' in files:
            try:
                for file in files.getlist('reference_files'):
                    if file and allowed_file(file.filename):
                        filename = secure_filename(file.filename)
                        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                        file.save(filepath)
                        
                        if filename.lower().endswith('.pdf'):
                            with open(filepath, 'rb') as f:
                                reference_content += f"\nPDF Content: {extract_text_from_pdf(f)}\n"
                        elif filename.lower().endswith('.docx'):
                            reference_content += f"\nDOCX Content: {extract_text_from_docx(filepath)}\n"
                        elif filename.lower().endswith('.txt'):
                            with open(filepath, 'r', encoding='utf-8') as f:
                                reference_content += f"\nText Content: {f.read()}\n"
            except Exception as e:
                response['error'] = f"File processing error: {str(e)}"
                return jsonify(response), 400

        # Generate with Gemini AI
        try:
            prompt = PROMPTS["assignment_prompt"].format(
                assignment_name=required_fields['assignment_name'],
                subject_area=required_fields['subject_area'],
                assignment_type=required_fields['assignment_type'],
                details=required_fields['details'],
                academic_level=params['academic_level'],
                word_count=params['word_count'],
                citation_style=params['citation_style'],
                output_format=params['output_format'],
                reference_content=reference_content if reference_content else "None provided",
                student_name=params['student_name'] or "Not specified",
                university=params['university'] or "Not specified",
                semester=params['semester'],
                submission_date=params['submission_date'] or datetime.now().strftime("%Y-%m-%d")
            )

            model = genai.GenerativeModel("gemini-2.5-flash")
            ai_response = model.generate_content(prompt)
            
            if not ai_response.text:
                raise ValueError("Empty response from AI")

            assignment_content = ai_response.text

        except Exception as e:
            response['error'] = f"AI generation failed: {str(e)}"
            return jsonify(response), 500

        # Prepare success response
        response.update({
            'success': True,
            'assignment_name': required_fields['assignment_name'],
            'subject_area': required_fields['subject_area'],
            'assignment_type': required_fields['assignment_type'],
            'result': assignment_content,
            'word_count': len(assignment_content.split()),
            'student_info': {
                'name': params['student_name'],
                'id': params['student_id'],
                'university': params['university'],
                'course': params['course'],
                'instructor': params['instructor'],
                'submission_date': params['submission_date']
            },
            'references_used': reference_content if params['include_references'] else None
        })

        return jsonify(response)

    except Exception as e:
        response['error'] = f"An error occurred: {str(e)}"
        response['debug']['traceback'] = traceback.format_exc()
        return jsonify(response), 500


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'txt', 'pdf', 'docx', 'doc'}

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)