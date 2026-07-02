# OncoReport: Oncology Decision Support & Patient Education Agent

OncoReport is an AI-powered oncology decision support and patient education system. It takes complex patient clinical profiles and biomarkers, normalizes gene symbols, translates brand drug names into generic active ingredients, crawls PubMed for relevant clinical studies, processes FDA labels, and synthesizes a structured, clinician-approved patient report in Korean.

The application is prepared as a capstone project for the Kaggle **"vibecoding-agents-capstone-project"** competition.

---

## 1. System Architecture & Tech Stack

```
                                  +-----------------------+
                                  |   React + TS Frontend  | (Vite, Port 5173)
                                  +-----------+-----------+
                                              | HTTP (JSON / CORS Proxy)
                                              v
                                  +-----------------------+
                                  |    FastAPI Backend    | (Uvicorn, Port 8000)
                                  +-----+-----+-----+-----+
                                        |     |     |
                 +----------------------+     |     +----------------------+
                 | (Plain SQL / AES-128)      | (HTTP REST / API calls)    | (Async executor)
                 v                            v                            v
      +---------------------+       +-------------------+        +-------------------+
      | SQLite DB           |       | External APIs     |        | PDF & Email Engine|
      | (patient_info.db)   |       | - OpenAI GPT-4o   |        | - xhtml2pdf       |
      +---------------------+       | - NCBI / PubMed   |        | - S3 / Local Storage
                                    | - OpenFDA         |        | - SendGrid / SMTP |
                                    +-------------------+        +-------------------+
```

### Backend (Python)
- **Framework**: FastAPI (Async-native API endpoints)
- **Database**: SQLite with `SQLAlchemy` (Async session driver `aiosqlite`)
- **LLM Synthesis**: OpenAI GPT-4o-mini
- **PDF Compiler**: `xhtml2pdf` (HTML-to-PDF rendering with custom CSS variables sanitization fallback)
- **Test Suite**: `pytest` + `pytest-asyncio` (53 tests covering all features)

### Frontend (React + TypeScript)
- **Bundler**: Vite
- **Styling**: Modern CSS variables & HSL-tailored premium palette with smooth layouts and interactive hover effects.
- **State Management**: React state hooks with centralized selected patient context and responsive tab management.

---

## 2. Core Features

1. **RxNorm Brand-to-Generic Translation**: Resolves branded prescription cancer drugs (e.g., Keytruda, Tagrisso) to generic active ingredients (Pembrolizumab, Osimertinib) using the OpenFDA API.
2. **Biomarker Normalization**: Standardizes raw oncology biomarker inputs (e.g., "EGFR L858R", "HER2+") into HUGO gene symbols, variant types, and HGVS nomenclature.
3. **NCBI PubMed Querying**: Searches PubMed literature for relevant clinical studies matching the combination of cancer type, stage, and normalized biomarkers.
4. **FDA Label Processing**: Dynamically extracts official FDA drug labels for indications, warnings, and adverse reactions.
5. **PDF Report Compilation & Delivery**: Compiles the clinical findings and patient-facing materials into a clean clinician-branded PDF report and emails it to the patient.

---

## 3. Proof of Security & Safety (보안 및 안전성 증명)

Designed with medical-grade safety and PII protection in mind:

### A. PII Data Encryption at Rest (AES-128)
- Patient sensitive fields (`name` and `email`) are encrypted before database insertion using AES-128 (via `cryptography.fernet.Fernet`).
- De-serialization automatically decrypts values when querying. 
- In development/CI, a warning log is raised and a session-scoped key is generated if no `ENCRYPTION_KEY` is present. No production secrets are hardcoded in the codebase.

### B. Anti-Leakage Safety Audit Scanner (정규식 기반 부작용 수치 유출 차단)
To prevent patient distress and clinical misunderstanding, a regular-expression audit scanner (`audit_patient_facing_text`) scans all patient-facing texts. It strips out sentences containing raw clinical efficacy statistics:
- **Efficacy Stats Blocked**: Median Overall Survival (OS) months, Progression-Free Survival (PFS) months, Objective Response Rate (ORR) percentages, Hazard Ratios (HR), and Survival Rate percentages.
- **Scan Keywords**: `OS`, `PFS`, `ORR`, `HR`, `전체 생존`, `무진행 생존`, `객관적 반응`, `반응률`, `생존율`, `위험비`, `overall survival`, `progression-free survival`, `response rate`, `hazard ratio`.
- **Logic**: Violating sentences are dropped from the description before being written to the patient report.

---

## 4. Setup & Local Execution Guide

### Prerequisites
- Python 3.11+
- Node.js 18+

### Setup Environment Variables
Create a `.env` file in the `backend/` directory based on `.env.example`:
```ini
DATABASE_URL=sqlite+aiosqlite:///./patient_info.db
OPENAI_API_KEY=your_openai_api_key
NCBI_API_KEY=your_ncbi_api_key_optional
OPENFDA_API_KEY=your_openfda_api_key_optional
ENCRYPTION_KEY=your_base64_32byte_fernet_key
```

*Note: For local development, if `ENCRYPTION_KEY` is not provided, the server will auto-generate a temporary session key.*

### Running the Backend (FastAPI)
```bash
cd backend
python -m venv .venv
# On Windows
.venv\Scripts\activate
# On macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Swagger UI will be available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Running the Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

### Running Tests
To run the full test suite (53 tests):
```bash
cd backend
.venv\Scripts\pytest
```

---

## 5. Repository Directory Tree

```
patient-information-agent/
├── backend/                    # FastAPI Backend
│   ├── app/
│   │   ├── api/               # API Routers (patients, report, etc.)
│   │   ├── core/              # Config, Security, Encryption, Mail, Storage
│   │   ├── db/                # DB Session manager
│   │   ├── models/            # SQLAlchemy Database Models (Plain SQL compatible)
│   │   ├── schemas/           # Pydantic schemas
│   │   └── modules/           # Module Business Logic
│   │       ├── drug_mapping/  # RxNorm Mapping
│   │       ├── biomarker_normalization/ # Gene Symbol/Variant standardizer
│   │       ├── pubmed/        # NCBI E-utilities client
│   │       ├── fda_label/     # OpenFDA parser & Safety Audit regex scanner
│   │       └── report/        # xhtml2pdf report compilation
│   ├── tests/                 # 53 pytest Test cases
│   ├── requirements.txt       # Python dependencies
│   └── pytest.ini             # Pytest discovery configuration
├── frontend/                  # React + Vite Frontend
│   ├── src/
│   │   ├── components/        # PatientManager, ClinicalProfileEditor, ReportViewer
│   │   ├── App.tsx            # Main tab state and routing orchestration
│   │   └── index.css          # Main styling & HSL design system definitions
│   └── vite.config.ts         # Vite build and localhost proxy setup
└── knowledge_base/            # Static side-effect files
```

---

## 6. Kaggle Capstone Key Concepts Mapping

| Key Concept | Demonstration Location | Description |
|---|---|---|
| **Agent / Multi-agent system (ADK)** | **Code**: `skills-projects/shopping-assistant/app/agent.py` | Implements Google's Agent Development Kit (ADK) `Agent` and `App` classes. |
| **MCP Server** | **Code**: `skills-projects/antigravity-skills/gemini-cli-skills/always-verify-gcp/SKILL.md` | Integrates and calls the Developer Knowledge MCP Server (`search_documents`) to verify CLI commands. |
| **Antigravity** | **Video** | The pair-programming developer assistant (Antigravity) that guided the design, code creation, testing, and security hardening of the project. |
| **Security features** | **Code & Video**: `backend/app/core/encryption.py` | Code: AES-128 Fernet encryption for PII, role verification, and regex-based safety filters. Video shows statistics censoring in action. |
| **Deployability** | **Video** | Video shows the local React frontend (Port 5173) and FastAPI backend (Port 8000) running dynamically and responding in real-time. |
| **Agent skills (Agents CLI)** | **Code**: `skills-projects/shopping-assistant/agents-cli-manifest.yaml` | Declares agent metadata configurations and directory specifications utilizing the Agents CLI (`acli`). |

