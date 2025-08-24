## XtarzLearn — Project Documentation

### Executive Summary
XtarzLearn is an AI-powered study assistant that uses Google Gemini (gemini-2.5-flash) to help learners create study guides, generate practice questions, explain complex topics, summarize long texts, and draft assignments and proposals. It provides a modern, responsive web interface built with Flask and Bootstrap, and renders AI output in visually rich HTML.

### Core Features
- **Study Guide Generator**: Structured guides by topic, level, and focus areas.
- **Practice Questions**: Multiple-choice, True/False, and Short Answer questions with explanations.
- **Explain Topic**: Clear, level-appropriate explanations of complex topics.
- **Summarize Text**: Comprehensive, brief, or key points summaries.
- **Assignment Generator**: Form-based academic/professional outputs, with optional reference files.
- **Proposal Generator**: Automatic generation or strict template-based filling.

### Architecture Overview
- **Frontend (Flask Templates + Static Assets)**
  - Templates: `templates/` (pages, reusable components, and sections)
  - Styling: Bootstrap 5 and custom CSS (`static/`)
  - Pages: `index`, `study_guide_page`, `practice_questions_page`, `explain_topic_page`, `summarize_page`, `proposal_page`, `assignment_input_page`
- **Backend (Flask App)**
  - Main application: `app.py`
  - REST-style JSON endpoints for AI features; form-post endpoints for assignment/proposal with file uploads
  - Upload constraints: extensions `txt, pdf, docx, doc`; file size up to 16MB
- **AI Engine**
  - Integration module: `study_assistant.py`
  - Model: Google Gemini `gemini-2.5-flash`
  - Prompt configuration: `prompts.json` (instructs HTML-rich formatting)

### Tech Stack
- **Backend**: Python 3.7+, Flask
- **AI**: `google-generativeai`
- **Config**: `python-dotenv`
- **UI**: Bootstrap 5, Font Awesome, custom CSS/JS
- **PDF (future-ready)**: `WeasyPrint` listed in requirements

### Installation & Setup
1. Install Python 3.7+.
2. Create and activate a virtual environment:
```bash
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # macOS/Linux
```
3. Install dependencies:
```bash
pip install -r requirements.txt
```
4. Create a `.env` file in project root:
```
GOOGLE_API_KEY=your_gemini_api_key
```
5. Run the app:
```bash
python app.py
```
- Server runs on `http://localhost:8000` (host `0.0.0.0`, debug `True`).

### Configuration
- **Environment**: `.env` → `GOOGLE_API_KEY`
- **Uploads**: `uploads/` is auto-created
  - Allowed types: `txt, pdf, docx, doc`
  - Max file size: 16MB

### User Interface Pages
- `/` — Home (hero + features)
- `/study-guide` — Study guide form & results
- `/practice-questions` — Question generation form & results
- `/explain-topic` — Topic explanation form & results
- `/summarize` — Summarization form & results
- `/proposal` — Proposal generation (auto or template-based)
- `/assignment-input` — Assignment generation (form + optional reference files)

### REST API Endpoints
All JSON endpoints return HTML-formatted text inside the JSON payload for direct rendering.

- `POST /create_guide`
  - Body (JSON): `{ "topic": str, "level": "beginner|intermediate|advanced", "focus_areas": str? }`
  - Response: `{ "guide": html_string }`
```bash
curl -X POST http://localhost:8000/create_guide \
  -H "Content-Type: application/json" \
  -d '{"topic":"Machine Learning","level":"intermediate","focus_areas":"neural networks"}'
```

- `POST /generate_questions`
  - Body (JSON): `{ "topic": str, "num_questions": int, "question_types": ["multiple_choice","true_false","short_answer"] }`
  - Response: `{ "questions": html_string }`
```bash
curl -X POST http://localhost:8000/generate_questions \
  -H "Content-Type: application/json" \
  -d '{"topic":"Python","num_questions":5,"question_types":["multiple_choice","true_false"]}'
```

- `POST /explain_topic`
  - Body (JSON): `{ "topic": str, "difficulty_level": "beginner|intermediate|advanced" }`
  - Response: `{ "explanation": html_string }`
```bash
curl -X POST http://localhost:8000/explain_topic \
  -H "Content-Type: application/json" \
  -d '{"topic":"Quantum Computing","difficulty_level":"beginner"}'
```

- `POST /summarize_text`
  - Body (JSON): `{ "text": str, "summary_type": "comprehensive|brief|key_points" }`
  - Response: `{ "summary": html_string }`
```bash
curl -X POST http://localhost:8000/summarize_text \
  -H "Content-Type: application/json" \
  -d '{"text":"<long text>","summary_type":"comprehensive"}'
```

- `POST /submit_assignment` (multipart/form-data)
  - Fields: `assignment_name` (required), `details` (required), `output_format` (e.g., Report), `word_count` (optional), `reference_files` (files[] optional)
  - Response: `{ success, assignment_name, output_format, result: html_string, uploaded_files: [str] }`
```bash
curl -X POST http://localhost:8000/submit_assignment \
  -F assignment_name="AI Ethics Report" \
  -F details="Discuss bias and mitigation" \
  -F output_format="Report" \
  -F word_count="1200" \
  -F reference_files=@notes.txt
```
  - Note: Reference file content is read as plain text for assignments. Non-text files may show an "Error reading <file>" note in the generated content.

- `POST /submit_proposal` (multipart/form-data)
  - Fields: `proposal_title` (required), `proposal_details` (required), `generation_option` ("auto"|"template"), `proposal_template` (optional file)
  - Behavior: When `generation_option='template'` and a template is provided, the model must strictly follow the uploaded template structure.
  - Response: `{ success, proposal_title, result: html_string }`
```bash
curl -X POST http://localhost:8000/submit_proposal \
  -F proposal_title="Smart Irrigation System" \
  -F proposal_details="Objectives, scope, timeline" \
  -F generation_option="template" \
  -F proposal_template=@template.docx
```

### Prompts & Customization
- File: `prompts.json`
  - Keys: `system_prompt`, `study_guide_prompt`, `practice_questions_prompt`, `explain_topic_prompt`, `summarize_text_prompt`, `assignment_prompt`, `proposal_prompt`
  - Outputs are styled with HTML (headings, lists, alert boxes) for a clean UI.
- Edit prompts to adjust tone, structure, and visual presentation of outputs.

### Error Handling
- Endpoints validate inputs and catch API/file errors, returning `{ "error": str }` with appropriate HTTP status codes.
- Secure filename handling and extension checks are applied. PDF/DOCX reading is supported for proposal templates; assignment references are read as plain text.

### Security Notes
- Keep the API key in `.env`; do not commit secrets.
- Enforce upload constraints (types and size limits).
- Use HTTPS behind a reverse proxy (e.g., Nginx) in production.

### Dependencies
- `google-generativeai==0.8.5`
- `flask==3.0.0`
- `python-dotenv==1.0.0`
- `WeasyPrint==61.0` (for potential PDF export)

### Project Structure
```
week 3 - Copy (5)/
├── app.py
├── study_assistant.py
├── prompts.json
├── templates/
│   ├── base.html
│   ├── components/
│   ├── sections/
│   ├── index.html
│   ├── study_guide_page.html
│   ├── practice_questions_page.html
│   ├── explain_topic_page.html
│   ├── summarize_page.html
│   └── proposal_page.html
├── static/
│   ├── *.css, *.js, images
├── uploads/
├── requirements.txt
├── README.md
└── PROJECT_DOCUMENTATION.md
```

### Known Limitations
- Dependent on network and external AI API; complex requests may be slower.
- Outputs are HTML; consumers should render HTML safely.
- README mentions port 5000; the application currently runs on port 8000 (this document reflects the correct port).

### Roadmap
- Authentication and saved user workspaces
- PDF/Markdown export (WeasyPrint integration)
- Rate limiting, observability, and structured logging
- Internationalization (multi-language UI)
- Automated tests and CI pipeline

### License & Credits
- License: MIT (see `README.md` for details)
- Credits: Google Gemini API, Flask, Bootstrap, Font Awesome

---
If you need a concise client-facing one-pager or a formal SRS, this documentation can be adapted accordingly. 
