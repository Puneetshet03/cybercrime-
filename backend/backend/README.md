# CYBERCRIME FORECAST AI – Backend

AI-Powered Cybercrime Prediction, Risk Analysis & Prevention System (FastAPI + ML Backend).

## Setup & Installation (VS Code / PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run FastAPI Server

```powershell
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: `http://127.0.0.1:8000/docs`
- CORS enabled for: `http://localhost:5173`

## Run Tests

```powershell
pytest -v
```
