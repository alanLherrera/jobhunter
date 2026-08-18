"""
Start the web interface.

    ./.venv/bin/python serve.py

Then open http://127.0.0.1:8000 in your browser.
"""

import uvicorn

if __name__ == "__main__":
    print("\n  jobhunter is running at  http://127.0.0.1:8000")
    print("  press Ctrl+C to stop\n")
    # host 127.0.0.1 means THIS machine only. Nothing on your network,
    # and nothing on the internet, can reach it.
    uvicorn.run("web.main:app", host="127.0.0.1", port=8000, reload=False)
