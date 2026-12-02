# SmartHire – VTU Mini Project

A Flask + MongoDB educational prototype for resume text extraction, explainable ATS-style matching, fresher/experienced tracks, recruiter ranking, and placement course enrollment.

## Requirements
- Windows 11
- Python 3.10+
- MongoDB Community Server running locally
- VS Code

## Setup (PowerShell)
1. Extract the ZIP and open the `SmartHire` folder in VS Code.
2. Open Terminal > New Terminal.
3. Create a virtual environment:
   ```powershell
   py -m venv venv
   ```
4. Activate it:
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, run this once in that terminal:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\venv\Scripts\Activate.ps1
   ```
5. Install dependencies:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
6. Copy `.env.example` to `.env`. Keep the default local MongoDB URI if your MongoDB runs on localhost.
7. Start MongoDB Community Server (Windows Services > MongoDB Server > Start, if not already running).
8. Run:
   ```powershell
   python app.py
   ```
9. Open `http://127.0.0.1:5000` in Chrome or Edge.
10. Check database connectivity at `http://127.0.0.1:5000/health`.

## Main routes
- `/` landing page
- `/register`, `/login`
- `/dashboard` candidate dashboard
- `/upload` resume upload and analysis
- `/courses` course catalogue and enrollment
- `/recruiter` recruiter dashboard
- `/jobs` recruiter job management

## Project structure
```text
SmartHire/
├── app.py
├── requirements.txt
├── .env.example
├── README.md
├── uploads/
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── auth.html
│   ├── candidate_dashboard.html
│   ├── upload.html
│   ├── analysis.html
│   ├── courses.html
│   ├── recruiter_dashboard.html
│   ├── jobs.html
│   └── error.html
└── static/
    ├── css/style.css
    └── js/main.js
```

## Important project notes
- The ATS calculation is a transparent, rule-based academic demonstration, not a commercial ATS, validated predictive model, or hiring decision.
- Fresher scoring gives more weight to skills and projects; experienced scoring gives more weight to evidence of work experience.
- The sample course catalogue links to external learning resources. SmartHire records enrollment status; it does not sell courses or process payments.
- Only upload resumes you have permission to process. This prototype stores uploaded files in the local `uploads` folder.
- Before public deployment, add CSRF protection, email verification, password reset, stronger validation, malware scanning, private file storage, retention controls, production secrets, HTTPS, and privacy/legal review.
- Recruiter candidate ranking is based on stored analysis scores and should not be used as the sole basis for hiring.
