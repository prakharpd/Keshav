"""Thin launcher so `python app.py` keeps working from the project
root exactly like before. All the real app code now lives under
backend/ — see backend/flask_app/app.py for the Flask app itself."""

from backend.flask_app.app import main

if __name__ == "__main__":
    main()
