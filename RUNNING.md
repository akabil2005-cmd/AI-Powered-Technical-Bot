# How to Run This Project — Step by Step

Follow these steps in order. All commands are for **Windows PowerShell** in the project folder `C:\Users\akabi\Downloads\mp`.

---

## Step 1: Make Sure Python Is Installed and Available

The error **"Python was not found"** usually means either:

- Python is not installed, or  
- Python is installed but the `python` command is not in your PATH, or  
- Windows is using the **Microsoft Store alias** instead of real Python.

### 1.1 Check if Python is installed

In PowerShell, try both:

```powershell
python --version
```

and:

```powershell
py --version
```

- If **`py --version`** works but **`python --version`** does not, use **`py`** instead of **`python`** in all steps below (e.g. `py -m venv venv`).
- If **both** fail, install Python first (see 1.2).
- If **either** shows a version (e.g. `Python 3.11.x` or `3.12.x`), you can continue to Step 2.

### 1.2 Install Python (if needed)

1. Go to **https://www.python.org/downloads/** and download the latest **Python 3** installer for Windows.
2. Run the installer.
3. **Important:** On the first screen, check **"Add python.exe to PATH"**.
4. Click **"Install Now"** (or **"Customize"** and then ensure **"Add Python to PATH"** is checked).
5. Close and reopen PowerShell, then run again:
   ```powershell
   python --version
   ```
   or:
   ```powershell
   py --version
   ```

### 1.3 If "Python was not found" but you know Python is installed

Windows sometimes uses an **App execution alias** that opens the Store instead of running Python:

1. Open **Settings** → **Apps** → **Advanced app settings** → **App execution aliases**.
2. Turn **off** the aliases for **"python.exe"** and **"python3.exe"** (so they don’t open the Store).
3. Make sure your real Python installation folder is in your **PATH** (e.g. `C:\Users\akabi\AppData\Local\Programs\Python\Python311\` and its `Scripts` subfolder).
4. Close and reopen PowerShell and try `python --version` or `py --version` again.

Use whichever command works (`python` or `py`) in the rest of this guide.

---

## Step 2: Open the Project Folder in PowerShell

1. Open PowerShell (or the integrated terminal in Cursor/VS Code).
2. Go to the project folder:
   ```powershell
   cd C:\Users\akabi\Downloads\mp
   ```
3. Confirm you’re in the right place:
   ```powershell
   dir
   ```
   You should see folders like `backend`, `data`, `frontend` and files like `requirements.txt`, `README.md`.

---

## Step 3: Create a Virtual Environment

Run **one** of these (use the same command that worked for `--version` in Step 1):

If `python` worked:

```powershell
python -m venv venv
```

If only `py` worked:

```powershell
py -m venv venv
```

- This creates a folder named **`venv`** in `C:\Users\akabi\Downloads\mp`.
- If you see no errors, the virtual environment was created. Continue to Step 4.

---

## Step 4: Activate the Virtual Environment

In the **same** PowerShell window (and still in `C:\Users\akabi\Downloads\mp`), run:

```powershell
.\venv\Scripts\Activate.ps1
```

Or:

```powershell
venv\Scripts\activate
```

- Your prompt should change to show **`(venv)`** at the beginning, for example:
  ```text
  (venv) PS C:\Users\akabi\Downloads\mp>
  ```
- If you get an error like **"running scripts is disabled"**, run this **once** in PowerShell (as Administrator if needed):
  ```powershell
  Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
  ```
  Then try activating again with `.\venv\Scripts\Activate.ps1`.

---

## Step 5: Install Dependencies

With the virtual environment **activated** (you should see `(venv)` in the prompt), run:

```powershell
pip install -r requirements.txt
```

- This installs Groq, sentence-transformers, FastAPI, DuckDuckGo search, etc.
- The first time, **sentence-transformers** will download a model; this can take a minute or two.
- Wait until the command finishes without errors.

---

## Step 6: Set Your Groq API Key

1. Get an API key from **https://console.groq.com/keys** (sign up or log in, then create a key).
2. In the project folder `C:\Users\akabi\Downloads\mp`, copy the example env file:
   - Copy the file **`.env.example`** and paste it in the same folder.
   - Rename the copy to **`.env`** (no `.example`).
3. Open **`.env`** in an editor and replace the placeholder with your real key:
   ```env
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
   Save the file.

---

## Step 7: Run the Application

Still in the same PowerShell window, with **`(venv)`** active and in **`C:\Users\akabi\Downloads\mp`**, run:

```powershell
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

- **Important:** The command must be run from the **project root** (`mp`), where the `backend` folder is. Do not run it from inside `backend`.
- You should see something like:
  ```text
  INFO:     Uvicorn running on http://0.0.0.0:8000
  INFO:     Application startup complete.
  ```
- The first request may be slower while the RAG model loads.

---

## Step 8: Open the App in Your Browser

1. Open a browser (Chrome, Edge, Firefox, etc.).
2. Go to: **http://localhost:8000**
3. You should see the Q&A Bot chat page. Type a question and click **Send**.

- Questions that match the knowledge base use **RAG** (you’ll see “Knowledge base”).
- Questions that don’t match well use **DuckDuckGo** (you’ll see “Web search”).

---

## Quick Reference — Full Sequence

Once Python and the venv are set up, you can use this sequence every time:

```powershell
cd C:\Users\akabi\Downloads\mp
.\venv\Scripts\Activate.ps1
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Then open **http://localhost:8000** in your browser.

---

## Troubleshooting

| Problem | What to do |
|--------|------------|
| `python` not found | Use `py` instead, or install Python and add it to PATH (Step 1). |
| `venv\Scripts\activate` not found | The venv wasn’t created; fix Python first, then run Step 3 again. |
| Script execution disabled | Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` and try activating again. |
| `No module named 'backend'` | You’re not in the project root. Run `cd C:\Users\akabi\Downloads\mp` and try again. |
| GROQ_API_KEY error in the app | Create `.env` from `.env.example` and put your real key in `GROQ_API_KEY`. |
| Port 8000 in use | Use another port: `uvicorn backend.main:app --reload --host 0.0.0.0 --port 8001` and open http://localhost:8001. |
