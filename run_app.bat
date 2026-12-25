@echo off
REM AI Smart Travel Planner - Windows launcher (run from the project folder)
if not exist venv (
    py -m venv venv
)
call venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
pause
