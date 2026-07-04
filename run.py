"""Dev server entry point: python run.py  ->  http://localhost:5000"""
from pokereq.api import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
