# InstaSaver (Streamlit Edition)

A **Streamlit** web app that downloads Instagram posts and reels using `gallery-dl` and converts them automatically:

1. **Multi-photo carousel** &rarr; merged losslessly in slide order into a single **PDF** (`img2pdf` + `Pillow`).
2. **Single photo** &rarr; saved as a **photo**.
3. **Video / Reel** &rarr; saved as a **video** (mixed carousels return both).

## Deploy on Streamlit Community Cloud

1. Unzip `insta-saver-streamlit.zip` and push the folder to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io), click **New app**, select your repo, and set the main file path to `app.py`.
3. **(Recommended for carousels)** Export your Instagram cookies from Firefox in Netscape `cookies.txt` format, open **App Settings &rarr; Secrets** in Streamlit Cloud, and add:
   ```toml
   IG_COOKIES_TXT = """
   # Netscape HTTP Cookie File
   .instagram.com	TRUE	/	TRUE	...
   """
   ```
   *(Alternatively, skip Secrets and upload/paste `cookies.txt` directly in the app sidebar.)*

## Run Locally (Ubuntu / Linux)

```bash
unzip insta-saver-streamlit.zip
cd insta-saver-streamlit
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
