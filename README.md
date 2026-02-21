# VNBR Physical Progress

Streamlit app for physical progress by estimate, item of work, and work group. Reads from an Excel file (`work completed.xlsx`) with **bills**, **agreement**, and **estimates** sheets.

## Run locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Place `work completed.xlsx` in the project root (same folder as `streamlit_app.py`). The app expects sheets: **Bills**, **Agreement**, and optionally **Estimates**.

---

## Deploy to Streamlit Community Cloud

1. Push this repo to **GitHub** (include `work completed.xlsx` in the repo if you want the app to have data, or the app will show “File not found” until you add it).
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub.
3. Click **New app**, choose this repo and branch.
4. Set **Main file path** to: `streamlit_app.py`.
5. Leave **Advanced settings** as default (Streamlit uses `requirements.txt` automatically).
6. Click **Deploy**.

The app will be available at `https://<your-app>.streamlit.app`. To use your own data, add `work completed.xlsx` to the repo or configure a different source later.

---

## Deploy to Render

1. Push this repo to **GitHub**.
2. Go to [render.com](https://render.com), sign in and connect your GitHub account.
3. **New** → **Web Service**.
4. Select this repository.
5. Use:
   - **Runtime:** Python 3
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:**  
     `streamlit run streamlit_app.py --server.port=$PORT --server.address=0.0.0.0 --server.headless=true`
6. (Optional) Add **work completed.xlsx** to the repo so the app has data.
7. Click **Create Web Service**.

Alternatively, if you use a [Render Blueprint](https://render.com/docs/blueprint-spec), the repo’s `render.yaml` already defines a web service with the same build and start commands.

---

## Environment (optional)

| Variable     | Description |
|-------------|-------------|
| `EXCEL_PATH` | Full path to the Excel file. Default: `work completed.xlsx` in the app directory. |

Set `EXCEL_PATH` in Streamlit Cloud (Advanced settings → Secrets) or in Render (Environment) if your file lives elsewhere.
