from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sys
import os
import threading
import time
import json
from pathlib import Path

# Add parent directory to path to import grabcad_scraper
sys.path.insert(0, str(Path(__file__).parent.parent))

import grabcad_scraper as gs

app = FastAPI(title="GrabCAD Scraper Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

scraper_state = {
    "is_running": False,
    "files_downloaded": 0,
    "current_model": "None",
    "config": None,
    "stop_flag": False,
    "driver": None,
    "logs": ["[System] Ready to start."],
    "file_counts": {
        ".par": 0, ".psm": 0, ".asm": 0, ".prt": 0, ".sldprt": 0,
        ".sldasm": 0, ".ipt": 0, ".iam": 0, ".dwg": 0, ".catpart": 0,
        ".catproduct": 0, ".step": 0, ".stp": 0, ".iges": 0, ".igs": 0,
        ".stl": 0, ".x_t": 0, ".x_b": 0, ".sat": 0, ".3dm": 0
    }
}

def add_log(message: str):
    scraper_state["logs"].append(f"[{time.strftime('%H:%M:%S')}] {message}")
    if len(scraper_state["logs"]) > 100:
        scraper_state["logs"] = scraper_state["logs"][-100:]

def count_files_by_extension():
    """Count files in downloads folder by extension."""
    counts = {
        ".par": 0, ".psm": 0, ".asm": 0, ".prt": 0, ".sldprt": 0,
        ".sldasm": 0, ".ipt": 0, ".iam": 0, ".dwg": 0, ".catpart": 0,
        ".catproduct": 0, ".step": 0, ".stp": 0, ".iges": 0, ".igs": 0,
        ".stl": 0, ".x_t": 0, ".x_b": 0, ".sat": 0, ".3dm": 0
    }
    if gs.DOWNLOAD_DIR.exists():
        for file in gs.DOWNLOAD_DIR.glob("*"):
            if file.is_file():
                ext = file.suffix.lower()
                if ext in counts:
                    counts[ext] += 1
    return counts

class ScraperConfig(BaseModel):
    email: str
    password: str
    extensions: list
    headless: bool = True

@app.get("/")
def health_check():
    return {"status": "ok", "message": "GrabCAD Scraper backend is running"}

@app.get("/status")
def get_status():
    # Update file counts dynamically from disk
    file_counts = count_files_by_extension()
    scraper_state["file_counts"] = file_counts
    return {
        "is_running": scraper_state["is_running"],
        "files_downloaded": scraper_state["files_downloaded"],
        "current_model": scraper_state["current_model"],
        "file_counts": file_counts
    }

@app.get("/file-counts")
def get_file_counts():
    """Return current file counts from disk."""
    counts = count_files_by_extension()
    scraper_state["file_counts"] = counts
    return counts

@app.get("/logs")
def get_logs():
    return {"logs": scraper_state["logs"]}

@app.post("/start")
def start_scraper(config: ScraperConfig):
    if scraper_state["is_running"]:
        return {"status": "already_running"}

    scraper_state["config"] = config
    scraper_state["is_running"] = True
    scraper_state["stop_flag"] = False
    scraper_state["files_downloaded"] = 0
    scraper_state["current_model"] = "Initializing..."
    scraper_state["logs"] = ["[System] Scraper started"]
    scraper_state["file_counts"] = {
        ".par": 0, ".psm": 0, ".asm": 0, ".prt": 0, ".sldprt": 0,
        ".sldasm": 0, ".ipt": 0, ".iam": 0, ".dwg": 0, ".catpart": 0,
        ".catproduct": 0, ".step": 0, ".stp": 0, ".iges": 0, ".igs": 0,
        ".stl": 0, ".x_t": 0, ".x_b": 0, ".sat": 0, ".3dm": 0
    }

    thread = threading.Thread(target=run_scraper, daemon=True)
    thread.start()

    return {"status": "started"}

@app.post("/stop")
def stop_scraper():
    scraper_state["stop_flag"] = True
    if scraper_state["driver"]:
        try:
            scraper_state["driver"].quit()
        except:
            pass
    scraper_state["is_running"] = False
    return {"status": "stopping"}

def run_scraper():
    try:
        config = scraper_state["config"]
        add_log("Loading state...")

        # Count existing files in downloads folder
        gs.DOWNLOAD_DIR.mkdir(exist_ok=True)
        existing_files = list(gs.DOWNLOAD_DIR.glob("*"))
        existing_count = len([f for f in existing_files if f.is_file()])
        gs.downloaded_count = existing_count
        scraper_state["files_downloaded"] = existing_count
        add_log(f"Found {existing_count} existing files")

        # Load or initialize state
        state_file = Path("state.json")
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text())
                gs.visited_models = set(data.get("visited_models", []))
                gs.downloaded_hashes = set(data.get("downloaded_hashes", []))
                add_log(f"Loaded visited models: {len(gs.visited_models)}")
            except:
                add_log("Could not load state file")
        else:
            gs.visited_models = set()
            gs.downloaded_hashes = set()
            add_log("Starting fresh with no previous state")

        gs.DOWNLOAD_DIR.mkdir(exist_ok=True)
        gs.TARGET_EXTENSIONS = tuple(config.extensions)
        add_log(f"Targeting extensions: {', '.join(gs.TARGET_EXTENSIONS)}")

        # Log initial file counts
        initial_counts = count_files_by_extension()
        scraper_state["file_counts"] = initial_counts
        counts_str = " | ".join([f"{k}: {v}" for k, v in initial_counts.items()])
        add_log(f"📦 Initial File Counts: {counts_str}")

        add_log("Logging into GrabCAD...")
        scraper_state["current_model"] = "Logging in..."
        driver = gs.make_driver(gs.DOWNLOAD_DIR)
        scraper_state["driver"] = driver

        if not gs.login(driver, config.email, config.password):
            add_log("❌ Login failed - check credentials")
            scraper_state["is_running"] = False
            scraper_state["current_model"] = "Login failed"
            driver.quit()
            return

        add_log("✓ Successfully logged in")
        lib_url_templates = gs.library_urls_for_extensions(gs.TARGET_EXTENSIONS)
        add_log(f"Browsing {len(lib_url_templates)} library feed(s)")

        for url_template in lib_url_templates:
            if scraper_state["stop_flag"]:
                break

            for page in range(1, gs.MAX_PAGES + 1):
                if scraper_state["stop_flag"]:
                    break

                scraper_state["current_model"] = f"Browsing page {page}"
                add_log(f"Fetching page {page}...")
                model_urls = gs.get_model_urls_from_library_page(driver, page, url_template)

                if not model_urls:
                    add_log("No more models in this feed")
                    break

                for model_url in model_urls:
                    if scraper_state["stop_flag"]:
                        break

                    if model_url in gs.visited_models:
                        continue

                    gs.visited_models.add(model_url)
                    slug = model_url.split("/")[-1]
                    scraper_state["current_model"] = f"Downloading: {slug}"
                    add_log(f"Processing: {slug}")

                    n = gs.scrape_model_page(driver, model_url)
                    gs.downloaded_count += n
                    scraper_state["files_downloaded"] = gs.downloaded_count
                    if n > 0:
                        add_log(f"✓ Downloaded {n} file(s)")
                        scraper_state["file_counts"] = count_files_by_extension()
                        counts = scraper_state["file_counts"]
                        ext_summary = " | ".join([f"{k}: {v}" for k, v in counts.items()])
                        add_log(f"📦 File Counts: {ext_summary}")

                    # Save state
                    gs.save_state()
                    time.sleep(gs.DELAY_BETWEEN_MODELS)

        scraper_state["is_running"] = False
        scraper_state["current_model"] = "Complete"
        add_log(f"✓ Scraping complete! Total: {gs.downloaded_count} files")
        driver.quit()

    except Exception as e:
        scraper_state["is_running"] = False
        scraper_state["current_model"] = f"Error: {str(e)}"
        add_log(f"❌ Error: {str(e)}")
        if scraper_state["driver"]:
            try:
                scraper_state["driver"].quit()
            except:
                pass
