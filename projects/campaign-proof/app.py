"""Start Campaign Proof: python app.py, then open http://127.0.0.1:5001"""

import os

from campaignproof.web import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5001")))
