# Sidegig Playwright Automation Framework

This framework is built to automate tasks on Sidegig using Playwright. It includes robust stealth capabilities, a hybrid auto/manual CAPTCHA solver, and humanized timing mechanics.

## Setup

1. **Install Python 3.9+**
2. **Setup Environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

## Anti-Detect Browser Integration (AdsPower, Dolphin)
If you are using a dedicated anti-detect browser, it is highly recommended you connect to it rather than launching the local Chromium instance.

1. Open your anti-detect browser profile and start it.
2. Ensure you have the Chrome DevTools Protocol (CDP) port exposed (e.g., `9222`).
3. Set the `CDP_URL` environment variable before running the script:
   - On Windows (CMD): `set CDP_URL=http://127.0.0.1:9222`
   - On Windows (PowerShell): `$env:CDP_URL="http://127.0.0.1:9222"`
4. When you run `main.py`, it will automatically connect to that running browser perfectly matching its fingerprint.

## Running the Bot Local Instance

If you are not using an Anti-detect browser, it will launch a local Chromium browser applying `playwright-stealth` and persisting cookies into the `browser_data/` folder.

```bash
python main.py
```

### Advanced Arguments

- `--speed`: Adjust the global delay multiplier.
  - `python main.py --speed 0.5` (Runs 2x faster, shorter delays)
  - `python main.py --speed 2.0` (Runs 2x slower, longer delays - safer)
- `--breaks`: Set the number of tasks completed before taking a long human break (5-15 mins).
  - `python main.py --breaks 10`
- `--headless`: Run the local Chromium invisibly in the background.

## Updating Volatile Selectors
Sidegig changes layout classes frequently to break bots. 
If the bot stops finding buttons, open `config.py` and update the `SELECTORS` dictionary by Inspecting the elements in your browser and grabbing their latest class or ID.
