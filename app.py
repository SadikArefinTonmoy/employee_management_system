"""Stable Flask entry point: python app.py / gunicorn app:app."""
from backend.application import app

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False)
