================================================================
  GrabCAD CAD File Scraper — Setup & Usage Guide
================================================================

WHAT IT DOES
------------
Logs into GrabCAD, browses the library, and automatically
downloads CAD files (.par, .prt, .step, etc.) to a local
"downloads" folder. It remembers which models it has already
visited so it never downloads the same file twice.


----------------------------------------------------------------
STEP 1 — CHECK IF PYTHON IS INSTALLED
----------------------------------------------------------------

1. Press  Windows + R  on your keyboard
2. Type  cmd  and press Enter
3. In the black window that opens, type:

       python --version

4. If you see something like  "Python 3.11.0"  you are good.
   Skip to STEP 3.

   If you see  "'python' is not recognized"  continue to STEP 2.


----------------------------------------------------------------
STEP 2 — INSTALL PYTHON (if not installed)
----------------------------------------------------------------

1. Go to:  https://www.python.org/downloads/
2. Click the big yellow "Download Python 3.x.x" button
3. Run the installer
4. IMPORTANT: On the first screen of the installer, tick the box
   that says "Add Python to PATH" before clicking Install Now
5. After install, close and reopen your Command Prompt (cmd)
6. Type  python --version  again to confirm it works


----------------------------------------------------------------
STEP 3 — INSTALL DEPENDENCIES
----------------------------------------------------------------

1. Open Command Prompt (Windows + R → type cmd → Enter)
2. Navigate to the folder where you extracted this zip.
   For example if you put it on your Desktop:

       cd %USERPROFILE%\Desktop\grabcad_scraper

3. Run:

       pip install -r requirements.txt

   Wait for it to finish (may take a minute).


----------------------------------------------------------------
STEP 4 — RUN THE SCRAPER
----------------------------------------------------------------

In the same Command Prompt window, run:

    python grabcad_scraper.py


WHAT HAPPENS NEXT:

1. A menu appears asking which CAD formats to download.
   Example — to download NX parts and STEP files, type:
       4,12
   Then press Enter.
   (Just press Enter with nothing typed to use the default: .par + .prt)

2. Enter your GrabCAD email address and password.
   (Your password will not be visible as you type — this is normal)

3. A Chrome browser window opens automatically.
   You will see it navigating GrabCAD by itself — this is normal.
   Do not close it.

4. Files are saved to a  "downloads"  folder that is created
   automatically next to the script.

5. To stop the scraper at any time, go back to the Command Prompt
   and press  Ctrl + C


----------------------------------------------------------------
RESUMING AFTER A STOP
----------------------------------------------------------------

The scraper saves its progress to a file called  state.json
automatically. If you stop and restart it, it will skip all
models it has already visited and continue from where it left off.


----------------------------------------------------------------
FILES IN THIS PACKAGE
----------------------------------------------------------------

  grabcad_scraper.py   — the main script
  requirements.txt     — list of Python packages needed
  README.txt           — this file


----------------------------------------------------------------
REQUIREMENTS
----------------------------------------------------------------

  - Windows 10 or 11
  - Python 3.10 or newer
  - Google Chrome installed (used for browser automation)
  - A GrabCAD account (free to create at https://grabcad.com)
  - Internet connection

================================================================
