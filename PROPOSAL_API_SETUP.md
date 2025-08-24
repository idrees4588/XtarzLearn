# Proposal API Integration Setup

## Overview
Your Flask app now has proxy routes that forward proposal requests to your separate proposal API. This allows you to use the new proposal generation features while keeping your existing Flask app structure.

## Setup Steps

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Add to your `.env` file:
```env
# Your existing key
GOOGLE_API_KEY=your_gemini_api_key_here

# Proposal API configuration
PROPOSAL_API_BASE=http://localhost:8000
```

### 3. Run Your Proposal API
In a separate terminal, run your proposal API:
```bash
# If using FastAPI (main.py)
python main.py

# If using simple server (simple_server.py)
python simple_server.py
```

### 4. Run Your Flask App
In another terminal:
```bash
python app.py
```

## How It Works

### Frontend (proposal_page.html)
- **Template Selection**: Choose from predefined templates, custom templates, or PDF uploads
- **Predefined Templates**: Business, Research, Project, Grant, Marketing proposals
- **Custom Templates**: Define your own structure
- **PDF Upload**: Upload a PDF template to follow its structure

### Backend (Flask Proxy Routes)
Your Flask app now has these new routes that proxy to your proposal API:

- `GET /api/templates` → Gets available proposal templates
- `POST /api/generate-proposal` → Generates proposal using predefined template
- `POST /api/generate-custom-proposal` → Generates proposal using custom template
- `POST /api/upload-pdf-template` → Uploads PDF and generates proposal
- `GET /api/download-pdf/<filename>` → Downloads generated PDF

### API Flow
1. User selects template type and fills form
2. Frontend sends request to Flask proxy route
3. Flask forwards request to your proposal API
4. Proposal API generates content using Gemini
5. Response flows back through Flask to frontend

## Port Configuration

**Important**: Your Flask app and proposal API are both configured to run on port 8000 by default. You need to change one of them:

### Option 1: Change Flask App Port
In `app.py`, change:
```python
app.run(debug=True, host='0.0.0.0', port=5000)  # Changed to 5000
```

### Option 2: Change Proposal API Port
In your proposal API files, change:
```python
# main.py (FastAPI)
uvicorn.run(app, host="0.0.0.0", port=8001)  # Changed to 8001

# simple_server.py
PORT = 8001  # Changed to 8001
```

Then update your `.env`:
```env
PROPOSAL_API_BASE=http://localhost:8001
```

## Testing

1. Start your proposal API (port 8000)
2. Start your Flask app (port 5000)
3. Go to `http://localhost:5000/proposal`
4. Select a template type and generate a proposal

## Troubleshooting

### Common Issues

1. **Port Conflicts**: Make sure Flask and proposal API use different ports
2. **CORS Issues**: The proposal API has CORS enabled, but Flask proxy should handle this
3. **API Not Running**: Check that your proposal API is running and accessible
4. **Environment Variables**: Ensure `PROPOSAL_API_BASE` is set correctly

### Debug Steps

1. Check proposal API is running: `http://localhost:8000/test`
2. Check Flask proxy routes: `http://localhost:5000/api/templates`
3. Check browser console for JavaScript errors
4. Check Flask app logs for proxy errors

## Features Available

- ✅ Predefined proposal templates (Business, Research, Project, Grant, Marketing)
- ✅ Custom template creation
- ✅ PDF template upload and processing
- ✅ PDF download for generated proposals
- ✅ Integration with existing Flask app
- ✅ Responsive UI with template selection
- ✅ Error handling and loading states
