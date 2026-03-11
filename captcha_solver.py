import os
import re
import base64
import logging

import requests
import numpy as np
import cv2
from playwright.sync_api import Page, TimeoutError

from config import SELECTORS, SCREENSHOTS_DIR, OLLAMA_HOST, OLLAMA_MODEL
from utils import random_delay, human_typing_delay

logger = logging.getLogger(__name__)

class CaptchaSolver:
    """
    Hybrid CAPTCHA solver for Sidegig numerical CAPTCHAs.
    Attempts auto-solve first via regex mathematical parsing.
    Falls back to a manual prompt if parsing fails or structure changes.
    """
    def __init__(self, page: Page):
        self.page = page
        self.ocr = None

    def solve(self, timeout: int = 5000) -> bool:
        """
        Detects if a CAPTCHA is present on the page and attempts to solve it.
        Returns True if resolved (or no captcha found), False on unrecoverable failure.
        """
        try:
            # Check for image CAPTCHA first
            if "captcha_image_element" in SELECTORS:
                try:
                    # Wait briefly to see if CAPTCHA image element explicitly becomes visible
                    self.page.wait_for_selector(SELECTORS["captcha_image_element"], timeout=timeout, state="visible")
                    logger.info("Image CAPTCHA detected on page. Initiating OCR solver...")
                    return self._auto_solve_image()
                except TimeoutError:
                    pass

            # Fallback to Text CAPTCHA element
            self.page.wait_for_selector(SELECTORS["captcha_text_element"], timeout=timeout)
            logger.info("Text CAPTCHA detected on page. Initiating solver...")
            return self._auto_solve()
            
        except TimeoutError:
            # No captcha found within timeout; likely not present on this page
            logger.debug("No CAPTCHA detected within timeout. Proceeding...")
            return True
        except Exception as e:
            logger.error(f"Unexpected error in solver init: {e}")
            return self._manual_fallback("Unexpected exception during captcha detection")
            
    def _auto_solve(self) -> bool:
        """
        Tries to parse the mathematical equation from the text element and fill the input.
        """
        try:
            # Extract text (e.g., "What is 15 + 3?")
            captcha_element = self.page.locator(SELECTORS["captcha_text_element"]).first
            text = captcha_element.inner_text().strip()
            
            logger.info(f"Captured CAPTCHA text: '{text}'")
            
            # Use Regex to find numbers and the operator
            # Matches patterns like "15+3", "15 + 3", "20 - 5"
            match = re.search(r'(\d+)\s*([\+\-\*])\s*(\d+)', text)
            
            if not match:
                return self._manual_fallback(f"Regex failed to parse equation from text: '{text}'")
                
            num1 = int(match.group(1))
            operator = match.group(2)
            num2 = int(match.group(3))
            
            # Calculate result
            result = 0
            if operator == '+':
                result = num1 + num2
            elif operator == '-':
                result = num1 - num2
            elif operator == '*':
                result = num1 * num2
            else:
                return self._manual_fallback(f"Unknown operator found: '{operator}'")
            
            logger.info(f"Auto-calculated answer: {num1} {operator} {num2} = {result}")
            
            # Simulate human delay before typing
            random_delay(1.5, 3.5)
            
            # Locate input field
            input_field = self.page.locator(SELECTORS["captcha_input"]).first
            
            if not input_field.is_visible():
                return self._manual_fallback("CAPTCHA input field is not visible using defined selectors.")
                
            input_field.click()
            human_typing_delay()
            
            # Type the result as a string
            input_field.fill(str(result))
            logger.info("Filled CAPTCHA input with answer.")
            
            # Human pause before continuing (submitting is usually handled by the caller or auto-submitted)
            random_delay(1.0, 2.0)
            return True
            
        except Exception as e:
            return self._manual_fallback(f"Exception during auto-solve: {e}")

    def _auto_solve_image(self) -> bool:
        """
        Takes a screenshot of the CAPTCHA image, preprocesses it for clarity,
        and sends it to the local Ollama API to solve the addition equation.
        Optimized for speed and accuracy.
        """
        try:
            # --- 1. Capture CAPTCHA image ---
            img_element = self.page.locator(SELECTORS["captcha_image_element"]).first
            img_bytes = img_element.screenshot(timeout=10000)

            # Save raw screenshot for debugging
            debug_path = os.path.join(SCREENSHOTS_DIR, "last_captcha_ollama.png")
            with open(debug_path, "wb") as f:
                f.write(img_bytes)

            # --- 2. Preprocess image with K-Means for higher contrast ---
            # This significantly improves Ollama's ability to read the digits
            nparr = np.frombuffer(img_bytes, np.uint8)
            img_cv = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            # K-Means to separate foreground (digits) from background
            pixels = img_cv.reshape((-1, 3)).astype(np.float32)
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
            _, labels, _ = cv2.kmeans(pixels, 2, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)

            # The most common cluster is background — set it to white, rest to black
            counts = np.bincount(labels.flatten())
            bg_label = np.argmax(counts)
            mask = labels.reshape(img_cv.shape[:2])
            binary = np.full(img_cv.shape[:2], 255, dtype=np.uint8)
            binary[mask != bg_label] = 0

            # Upscale for clearer reading by the vision model
            binary = cv2.resize(binary, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)

            success, encoded_img = cv2.imencode('.png', binary)
            if not success:
                return self._manual_fallback("Failed to encode preprocessed CAPTCHA image.")
            img_bytes = encoded_img.tobytes()

            # Encode preprocessed image for Ollama
            img_base64 = base64.b64encode(img_bytes).decode('utf-8')

            # --- 3. Query Ollama ---
            logger.info(f"Sending CAPTCHA to Ollama ({OLLAMA_MODEL})...")
            prompt_text = (
                "This CAPTCHA image contains an addition equation with two numbers and a + sign.\n"
                "TASK:\n"
                "1. Look carefully at the image and read the two numbers (digits may be low contrast).\n"
                "2. Respond in EXACTLY this format:\n"
                "NUMBERS: A + B = C\n"
                "(where A and B are the numbers you see, and C is their sum)"
            )
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": prompt_text,
                "images": [img_base64],
                "stream": False,
                "options": {"temperature": 0.0, "num_predict": 24}
            }
            logger.debug(f"Ollama payload prompt: {prompt_text}")
            
            response = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120)
            response.raise_for_status()
            result_text = response.json().get("response", "").strip()
            logger.info(f"Ollama raw result text: '{result_text}'")
            logger.debug(f"Ollama full response JSON: {response.json()}")

            # --- 4. Parse result ---
            # Strip LaTeX blocks, $, = signs
            cleaned = re.sub(r'\\\[.*?\\\]', ' ', result_text, flags=re.DOTALL)
            cleaned = re.sub(r'\\[a-zA-Z]+\{([^}]*)\}', r'\1', cleaned)
            cleaned = cleaned.replace('$', '').replace('=', '')

            # Try explicit addition first (most reliable)
            plus_match = re.search(r'(\d+)\s*\+\s*(\d+)', cleaned)
            if plus_match:
                result = int(plus_match.group(1)) + int(plus_match.group(2))
                logger.info(f"Computed: {plus_match.group(1)} + {plus_match.group(2)} = {result}")
            else:
                # Fall back to extracting the last number in the response
                nums = re.findall(r'\d+', cleaned)
                if not nums:
                    return self._manual_fallback(f"No number found in Ollama output: '{result_text}'")
                result = int(nums[-1])
                logger.info(f"Fallback digit from Ollama: {result}")

            # --- 5. Dismiss any blocking modals before filling the CAPTCHA input ---
            random_delay(0.8, 1.5)
            try:
                # usernameModal or similar overlays can block pointer events
                modal = self.page.locator("#usernameModal, .modal.show, [role='dialog']").first
                if modal.is_visible(timeout=1500):
                    logger.info("Blocking modal detected — attempting to dismiss it...")
                    # Try pressing Escape first (fastest)
                    self.page.keyboard.press("Escape")
                    random_delay(0.5, 1.0)
                    # If still visible, try clicking a close/dismiss button
                    if modal.is_visible(timeout=1000):
                        close_btn = modal.locator("button[data-dismiss='modal'], .btn-close, button:has-text('Close'), button:has-text('×')").first
                        if close_btn.is_visible():
                            close_btn.click()
                            random_delay(0.5, 1.0)
                    logger.info("Modal dismissed.")
            except Exception:
                pass  # No modal found or already dismissed — continue

            # --- 6. Fill CAPTCHA input ---
            input_field = self.page.locator(SELECTORS["captcha_input"]).first
            if not input_field.is_visible():
                return self._manual_fallback("CAPTCHA input field not visible.")
            input_field.click()
            input_field.fill(str(result))
            logger.info(f"Filled CAPTCHA input: {result}")
            random_delay(0.5, 1.0)
            return True

        except requests.exceptions.RequestException as e:
            return self._manual_fallback(f"Ollama network error: {e}")
        except Exception as e:
            return self._manual_fallback(f"Exception in image CAPTCHA solver: {e}")

    def _manual_fallback(self, reason: str) -> bool:
        """
        Halts automation and alerts the user to manually solve the CAPTCHA.
        """
        logger.warning(f"\n{'='*50}")
        logger.warning(f"⚠️ MANUAL CAPTCHA FALLBACK TRIGGERED ⚠️")
        logger.warning(f"Reason: {reason}")
        logger.warning("The script is now paused.")
        logger.warning(f"Please look at the browser window, solve the CAPTCHA manually,")
        logger.warning(f"and press ENTER in this console when done.")
        logger.warning(f"{'='*50}\n")
        
        try:
            # Play a console bell alert to grab attention
            print('\a')
            
            # Halt execution until user presses enter
            input("Press ENTER here after you have manually solved the CAPTCHA...")
            
            logger.info("Manual intervention recorded. Resuming automation...")
            return True
        except KeyboardInterrupt:
            logger.error("User aborted during manual CAPTCHA fallback.")
            return False
