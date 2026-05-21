"""
GrabCAD .par / .prt downloader
Logs into GrabCAD, browses the Solid Edge library, and downloads CAD files.

Usage:
    python grabcad_scraper.py
    # Enter your GrabCAD email and password when prompted
    # OR set env vars: GRABCAD_EMAIL and GRABCAD_PASSWORD
"""

import os
import json
import time
import hashlib
import logging
import getpass
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

# ── Config ─────────────────────────────────────────────────────────────────────
DOWNLOAD_DIR = Path("downloads")
STATE_FILE = Path("state.json")   # persists visited models and downloaded hashes
LOG_FILE = "grabcad_scraper.log"
MAX_PAGES = 999
DELAY_BETWEEN_MODELS = 3
PAGE_LOAD_TIMEOUT = 30

LIBRARY_BASE = "https://grabcad.com/library"

# GrabCAD software filter slug for each extension
# Multiple extensions can share the same GrabCAD filter slug
EXT_TO_GRABCAD_SOFTWARE = {
    ".par":        "solid-edge",
    ".psm":        "solid-edge",
    ".asm":        "solid-edge",       # also creo, but solid-edge is primary here
    ".prt":        "nx",               # NX/Unigraphics; also covers Creo .prt
    ".sldprt":     "solidworks",
    ".sldasm":     "solidworks",
    ".ipt":        "autodesk-inventor",
    ".iam":        "autodesk-inventor",
    ".dwg":        "autocad",
    ".CATPart":    "catia",
    ".CATProduct": "catia",
    ".step":       "",                 # no software filter — search all
    ".stp":        "",
    ".iges":       "",
    ".igs":        "",
    ".stl":        "",
    ".x_t":        "",
    ".x_b":        "",
    ".sat":        "",
    ".3dm":        "rhino",
}

# All supported CAD extensions the user can choose from
ALL_EXTENSIONS = {
    "1":  (".par",        "Solid Edge part"),
    "2":  (".psm",        "Solid Edge sheet metal"),
    "3":  (".asm",        "Solid Edge / Creo assembly"),
    "4":  (".prt",        "NX / Creo / Pro-E part"),
    "5":  (".sldprt",     "SolidWorks part"),
    "6":  (".sldasm",     "SolidWorks assembly"),
    "7":  (".ipt",        "Autodesk Inventor part"),
    "8":  (".iam",        "Autodesk Inventor assembly"),
    "9":  (".dwg",        "AutoCAD drawing"),
    "10": (".CATPart",    "CATIA part"),
    "11": (".CATProduct", "CATIA assembly"),
    "12": (".step",       "STEP (universal)"),
    "13": (".stp",        "STEP (universal, alt ext)"),
    "14": (".iges",       "IGES (universal)"),
    "15": (".igs",        "IGES (universal, alt ext)"),
    "16": (".stl",        "STL mesh / 3D print"),
    "17": (".x_t",        "Parasolid text"),
    "18": (".x_b",        "Parasolid binary"),
    "19": (".sat",        "ACIS solid"),
    "20": (".3dm",        "Rhino 3D"),
}


def library_urls_for_extensions(exts: tuple[str, ...]) -> list[str]:
    """Return the unique GrabCAD library URLs to crawl for the chosen extensions."""
    slugs: set[str] = set()
    for ext in exts:
        slug = EXT_TO_GRABCAD_SOFTWARE.get(ext.lower(), "")
        slugs.add(slug)

    urls = []
    for slug in slugs:
        if slug:
            urls.append(f"{LIBRARY_BASE}?softwares={slug}&page={{page}}")
        else:
            urls.append(f"{LIBRARY_BASE}?page={{page}}")  # no filter — all models
    return urls

# Populated at startup from user choice — used throughout the module
TARGET_EXTENSIONS: tuple[str, ...] = ()


def choose_extensions() -> tuple[str, ...]:
    print("\n╔══════════════════════════════════════════════╗")
    print("║        Select CAD formats to download        ║")
    print("╚══════════════════════════════════════════════╝")
    for num, (ext, label) in ALL_EXTENSIONS.items():
        print(f"  {num:>2}.  {ext:<12}  {label}")
    print("\nEnter numbers separated by commas (e.g. 1,4,12)")
    print("Or press Enter for default: .par + .prt")
    raw = input("Your choice: ").strip()

    if not raw:
        chosen = (".par", ".prt")
    else:
        chosen = []
        for token in raw.split(","):
            token = token.strip()
            if token in ALL_EXTENSIONS:
                chosen.append(ALL_EXTENSIONS[token][0])
            else:
                print(f"  Ignoring unknown option: {token!r}")
        if not chosen:
            print("No valid choices — defaulting to .par + .prt")
            chosen = [".par", ".prt"]

    print(f"\nWill download: {', '.join(chosen)}\n")
    return tuple(chosen)

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# ── State ──────────────────────────────────────────────────────────────────────
downloaded_hashes: set[str] = set()
visited_models: set[str] = set()
downloaded_count = 0


def load_state() -> None:
    global downloaded_hashes, visited_models, downloaded_count
    if not STATE_FILE.exists():
        return
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        visited_models = set(data.get("visited_models", []))
        downloaded_hashes = set(data.get("downloaded_hashes", []))
        downloaded_count = data.get("downloaded_count", 0)
        log.info("Resumed state: %d models visited, %d files downloaded previously.",
                 len(visited_models), downloaded_count)
    except Exception as exc:
        log.warning("Could not load state file: %s", exc)


def save_state() -> None:
    try:
        STATE_FILE.write_text(
            json.dumps({
                "visited_models": sorted(visited_models),
                "downloaded_hashes": sorted(downloaded_hashes),
                "downloaded_count": downloaded_count,
            }, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:
        log.warning("Could not save state: %s", exc)


# ── Browser setup ──────────────────────────────────────────────────────────────

def make_driver(download_dir: Path) -> webdriver.Chrome:
    opts = Options()
    # Run visible so you can see what's happening (change to headless if preferred)
    # opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)

    # Tell Chrome to auto-download to our folder without prompting
    prefs = {
        "download.default_directory": str(download_dir.resolve()),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
        "plugins.always_open_pdf_externally": True,
    }
    opts.add_experimental_option("prefs", prefs)

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    return driver


# ── GrabCAD login ──────────────────────────────────────────────────────────────

def login(driver: webdriver.Chrome, email: str, password: str) -> bool:
    log.info("Logging into GrabCAD…")
    driver.get("https://grabcad.com/login")
    wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT)
    time.sleep(3)  # let JS render the page fully

    # Debug: dump all input fields so we can see the real IDs/names
    inputs = driver.find_elements(By.TAG_NAME, "input")
    log.info("Input fields found on login page:")
    for inp in inputs:
        log.info("  tag=input id=%r name=%r type=%r placeholder=%r",
                 inp.get_attribute("id"),
                 inp.get_attribute("name"),
                 inp.get_attribute("type"),
                 inp.get_attribute("placeholder"))

    try:
        # Try multiple selector strategies for the email field
        email_field = None
        for selector in [
            (By.ID, "user_email"),
            (By.NAME, "user[email]"),
            (By.CSS_SELECTOR, 'input[type="email"]'),
            (By.CSS_SELECTOR, 'input[placeholder*="email" i]'),
            (By.CSS_SELECTOR, 'input[placeholder*="Email" i]'),
        ]:
            try:
                email_field = driver.find_element(*selector)
                log.info("Found email field with selector: %s=%r", *selector)
                break
            except NoSuchElementException:
                continue

        if email_field is None:
            log.error("Could not find email input field.")
            return False

        email_field.clear()
        email_field.send_keys(email)

        # Try multiple selector strategies for the password field
        pw_field = None
        for selector in [
            (By.ID, "user_password"),
            (By.NAME, "user[password]"),
            (By.CSS_SELECTOR, 'input[type="password"]'),
            (By.CSS_SELECTOR, 'input[placeholder*="password" i]'),
        ]:
            try:
                pw_field = driver.find_element(*selector)
                log.info("Found password field with selector: %s=%r", *selector)
                break
            except NoSuchElementException:
                continue

        if pw_field is None:
            log.error("Could not find password input field.")
            return False

        pw_field.clear()
        pw_field.send_keys(password)

        # Try multiple selector strategies for submit button
        submit = None
        for selector in [
            (By.NAME, "commit"),
            (By.CSS_SELECTOR, 'button[type="submit"]'),
            (By.CSS_SELECTOR, 'input[type="submit"]'),
            (By.XPATH, '//button[contains(text(),"Sign in") or contains(text(),"Log in") or contains(text(),"Login")]'),
        ]:
            try:
                submit = driver.find_element(*selector)
                log.info("Found submit button with selector: %s=%r", *selector)
                break
            except NoSuchElementException:
                continue

        if submit is None:
            log.error("Could not find submit button.")
            return False

        submit.click()

        # Wait for redirect away from login page
        try:
            wait.until(EC.url_changes("https://grabcad.com/login"))
        except TimeoutException:
            pass
        time.sleep(3)

        log.info("Current URL after login attempt: %s", driver.current_url)

        if "login" in driver.current_url:
            log.error("Login failed — still on login page. Check credentials.")
            return False

        log.info("Logged in successfully.")
        return True

    except Exception as exc:
        log.error("Login error: %s", exc)
        return False


# ── Download helpers ───────────────────────────────────────────────────────────

def get_cookies_for_requests(driver: webdriver.Chrome) -> dict:
    """Extract Selenium cookies into a requests-compatible dict."""
    return {c["name"]: c["value"] for c in driver.get_cookies()}


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_filename(name: str, ext: str) -> str:
    name = "".join(c if c.isalnum() or c in "._- " else "_" for c in name).strip()
    return (name[:80] or "file") + ext


def download_file(url: str, filename: str, cookies: dict) -> bool:
    global downloaded_count
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Referer": "https://grabcad.com/",
        }
        resp = requests.get(url, headers=headers, cookies=cookies, timeout=60, stream=True)
        resp.raise_for_status()

        data = b"".join(resp.iter_content(65536))
        if len(data) < 200:
            log.debug("Response too small, skipping: %s", url)
            return False

        h = file_hash(data)
        if h in downloaded_hashes:
            log.info("Duplicate, skipping: %s", filename)
            return False
        downloaded_hashes.add(h)

        dest = DOWNLOAD_DIR / filename
        counter = 1
        stem = dest.stem
        while dest.exists():
            dest = DOWNLOAD_DIR / f"{stem}_{counter}{dest.suffix}"
            counter += 1

        dest.write_bytes(data)
        downloaded_count += 1
        log.info("✓ [%d] %s (%d KB)", downloaded_count, dest.name, len(data) // 1024)
        return True

    except Exception as exc:
        log.debug("Download error %s: %s", url, exc)
        return False


# ── ZIP extraction ─────────────────────────────────────────────────────────────

def extract_cad_from_zip(zip_path: Path) -> int:
    """Extract .par/.prt files from a zip into DOWNLOAD_DIR. Returns count saved."""
    import zipfile
    global downloaded_count
    saved = 0
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if any(member.lower().endswith(ext) for ext in TARGET_EXTENSIONS):
                    data = zf.read(member)
                    h = file_hash(data)
                    if h in downloaded_hashes:
                        continue
                    downloaded_hashes.add(h)
                    fname = Path(member).name
                    fname = "".join(c if c.isalnum() or c in "._- " else "_" for c in fname)
                    dest = DOWNLOAD_DIR / fname
                    counter = 1
                    stem = dest.stem
                    while dest.exists():
                        dest = DOWNLOAD_DIR / f"{stem}_{counter}{dest.suffix}"
                        counter += 1
                    dest.write_bytes(data)
                    downloaded_count += 1
                    saved += 1
                    log.info("✓ [%d] %s (%d KB) from %s",
                             downloaded_count, dest.name, len(data) // 1024, zip_path.name)
    except Exception as exc:
        log.debug("ZIP extract error %s: %s", zip_path, exc)
    finally:
        try:
            zip_path.unlink()
        except Exception:
            pass
    return saved


def wait_for_new_zip(before: set[str], timeout: int = 30) -> Path | None:
    """Wait until a new .zip file appears in DOWNLOAD_DIR. Returns its path or None."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = {p.name for p in DOWNLOAD_DIR.glob("*.zip")}
        new = current - before
        if new:
            zip_path = DOWNLOAD_DIR / next(iter(new))
            # wait until file stops growing (download complete)
            prev_size = -1
            for _ in range(20):
                size = zip_path.stat().st_size
                if size == prev_size and size > 0:
                    return zip_path
                prev_size = size
                time.sleep(1)
            return zip_path
        # also check for .crdownload (Chrome partial download)
        time.sleep(1)
    return None


# ── GrabCAD model page scraper ─────────────────────────────────────────────────

def scrape_model_page(driver: webdriver.Chrome, model_url: str) -> int:
    """
    Visit a GrabCAD model page, click Download, wait for the ZIP,
    extract any .par/.prt files. Returns number of files saved.
    """
    driver.get(model_url)
    time.sleep(3)

    slug = model_url.rstrip("/").split("/")[-1]

    # Snapshot existing zips before download
    zips_before = {p.name for p in DOWNLOAD_DIR.glob("*.zip")}

    try:
        # Debug: log all links on the page to find the real download selector
        all_links = driver.find_elements(By.TAG_NAME, "a")
        log.info("  Links on page (%d total):", len(all_links))
        for lnk in all_links[:30]:
            href = lnk.get_attribute("href") or ""
            txt = lnk.text.strip()[:40]
            cls = lnk.get_attribute("class") or ""
            if txt or "download" in href.lower() or "download" in cls.lower():
                log.info("    text=%r href=%r class=%r", txt, href, cls)

        # Find the Download button — use short per-selector timeout
        quick_wait = WebDriverWait(driver, 4)
        dl_btn = None
        for selector in [
            (By.XPATH, '//*[contains(translate(text(),"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz"),"download files")]'),
            (By.XPATH, '//a[contains(@href,"/download")]'),
            (By.XPATH, '//*[contains(text(),"Download")]'),
            (By.CSS_SELECTOR, 'a.download-model'),
            (By.CSS_SELECTOR, '[data-action="download"]'),
            (By.XPATH, '//*[contains(@class,"download")]'),
        ]:
            try:
                dl_btn = quick_wait.until(EC.element_to_be_clickable(selector))
                log.info("  Found download btn with selector %s=%r, text=%r", selector[0], selector[1], dl_btn.text.strip())
                break
            except TimeoutException:
                continue

        if dl_btn is None:
            log.info("  No download button found on %s", slug)
            return 0

        href = dl_btn.get_attribute("href") or ""
        log.debug("  Download href: %s", href)

        # If it's a direct link to a file, use requests
        if any(href.lower().split("?")[0].endswith(ext) for ext in TARGET_EXTENSIONS):
            cookies = get_cookies_for_requests(driver)
            ext = Path(href.lower().split("?")[0]).suffix
            fname = safe_filename(slug, ext)
            return 1 if download_file(href, fname, cookies) else 0

        # Otherwise click and wait for zip to appear
        dl_btn.click()
        log.info("  Clicked download button, waiting for ZIP…")
        time.sleep(2)

        zip_path = wait_for_new_zip(zips_before, timeout=45)
        if zip_path:
            log.info("  Got ZIP: %s", zip_path.name)
            return extract_cad_from_zip(zip_path)
        else:
            log.info("  No ZIP appeared for %s — checking for direct file links", slug)
            # Last resort: scan page source for direct .par/.prt hrefs
            soup = BeautifulSoup(driver.page_source, "html.parser")
            cookies = get_cookies_for_requests(driver)
            found = 0
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if any(href.lower().split("?")[0].endswith(ext) for ext in TARGET_EXTENSIONS):
                    ext = Path(href.lower().split("?")[0]).suffix
                    fname = safe_filename(slug, ext)
                    if download_file(href, fname, cookies):
                        found += 1
            return found

    except Exception as exc:
        log.debug("Error on model page %s: %s", model_url, exc)
        return 0


# ── Library page scraper ───────────────────────────────────────────────────────

# URL fragments that are navigation/UI, not real model slugs
_LIBRARY_SKIP = {
    "new", "search", "trending", "recent", "popular",
    "featured", "staff_picks", "challenges", "tags",
}

def get_model_urls_from_library_page(driver: webdriver.Chrome, page: int, url_template: str) -> list[str]:
    """Return model page URLs from a GrabCAD library listing page."""
    url = url_template.format(page=page)
    driver.get(url)
    time.sleep(3)  # let JS render

    soup = BeautifulSoup(driver.page_source, "html.parser")
    model_urls = []

    for a in soup.find_all("a", href=True):
        href = a["href"].split("?")[0].rstrip("/")
        if "/library/" not in href:
            continue
        slug = href.split("/library/")[-1].split("/")[0]
        # must be a real slug: non-empty, not a reserved word, no extra path segments like /download
        if not slug or slug in _LIBRARY_SKIP or "/" in slug:
            continue
        full = f"https://grabcad.com/library/{slug}"
        if full not in model_urls:
            model_urls.append(full)

    log.info("Page %d → %d model links", page, len(model_urls))
    return model_urls


# ── Main ───────────────────────────────────────────────────────────────────────

def run():
    global TARGET_EXTENSIONS
    DOWNLOAD_DIR.mkdir(exist_ok=True)
    load_state()

    TARGET_EXTENSIONS = choose_extensions()

    email = os.environ.get("GRABCAD_EMAIL") or input("GrabCAD email: ").strip()
    password = os.environ.get("GRABCAD_PASSWORD") or getpass.getpass("GrabCAD password: ")

    driver = make_driver(DOWNLOAD_DIR)
    try:
        if not login(driver, email, password):
            return

        lib_url_templates = library_urls_for_extensions(TARGET_EXTENSIONS)
        log.info("Crawling %d library feed(s): %s", len(lib_url_templates),
                 [t.format(page=1) for t in lib_url_templates])
        log.info("Ctrl+C to stop at any time. Files → '%s/'", DOWNLOAD_DIR)

        for url_template in lib_url_templates:
            log.info("══ Feed: %s ══", url_template.format(page="N"))
            for page in range(1, MAX_PAGES + 1):
                log.info("  Page %d", page)
                model_urls = get_model_urls_from_library_page(driver, page, url_template)

                if not model_urls:
                    log.info("  No more models in this feed.")
                    break

                for model_url in model_urls:
                    if model_url in visited_models:
                        continue
                    visited_models.add(model_url)

                    log.info("Model: %s", model_url)
                    n = scrape_model_page(driver, model_url)
                    if n == 0:
                        log.info("  No %s files found on this model page.", "/".join(TARGET_EXTENSIONS))
                    save_state()
                    time.sleep(DELAY_BETWEEN_MODELS)

                log.info("Total downloaded so far: %d file(s)", downloaded_count)

    except KeyboardInterrupt:
        log.info("\nStopped by user.")
    finally:
        driver.quit()
        log.info("Done. %d file(s) saved to '%s/'.", downloaded_count, DOWNLOAD_DIR)


if __name__ == "__main__":
    run()
