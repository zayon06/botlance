import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent
USER_DATA_DIR = os.path.join(BASE_DIR, "browser_data")
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "screenshots")

# Sidegig Constants
SIDEGIG_BASE_URL = "https://app.sidegig.co"
SIDEGIG_TASKS_URL = f"{SIDEGIG_BASE_URL}/tasks/available"
SIDEGIG_DASHBOARD_URL = f"{SIDEGIG_BASE_URL}/dashboard"
SIDEGIG_LOGIN_URL = f"{SIDEGIG_BASE_URL}/login"

# CSS Selectors (Note: These are volatile and may require updates)
SELECTORS = {
    # Login Page Example
    "login_email": 'input#email',  # Field uses name="identity", id="email", type="text"
    "login_password": 'input[name="password"]',
    "login_submit": 'button[type="submit"]',
    
    # Task Dashboard
    # The tasks are in a table row inside the #taskTable
    "task_card": '#taskTable tbody tr',
    "task_title": '.socialPlat p',
    "task_url_button": 'td:last-child a', # The arrow icon link at the end of the row
    "task_reward": 'td:nth-child(2) a', # The points cell
    
    # Task Submission Page
    "proof_upload_input": 'input#proof_video',  # Actual ID from HTML (was proof_image)
    "proof_submit_button": 'button#task_submit_btn',  # Hidden behind a JS countdown timer
    
    # CAPTCHA Page / Elements
    "captcha_text_element": '.captcha-question, h3', # "What is 15 + 3?"
    "captcha_image_element": 'fieldset.current img[src*="captcha"], img[src*="captcha"]', # Math expression image
    "captcha_input": 'input[name="captcha_answer"], input[placeholder*="answer" i], input[name="captcha"], input[placeholder*="captcha" i]'
}

# Browser Config
DEFAULT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# Ollama Configuration for Local OCR
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_MODEL = "qwen2.5vl:3b"

# Whether to connect to CDP URL (Anti-detect browser like AdsPower) or launch local
# If set, it will connect instead of launching locally.
CDP_URL = os.getenv("CDP_URL", None) # e.g. "http://127.0.0.1:9222"

# Ensure directories exist
os.makedirs(USER_DATA_DIR, exist_ok=True)
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
