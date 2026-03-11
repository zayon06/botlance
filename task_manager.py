import os
import time
import logging
from typing import List, Dict, Optional
import cv2
import numpy as np
from playwright.sync_api import Page, TimeoutError

from config import SELECTORS, SIDEGIG_TASKS_URL, SCREENSHOTS_DIR
from utils import random_delay, human_typing_delay

logger = logging.getLogger(__name__)


class TaskManager:
    """
    Handles scraping tasks from the Sidegig dashboard, executing them in new tabs,
    and submitting proof.
    """
    def __init__(self, main_page: Page, browser_manager):
        self.page = main_page
        self.browser_manager = browser_manager
        self.current_page = 1  # Start from page 1
        
    def navigate_to_dashboard(self) -> bool:
        """Navigates to the Sidegig tasks dashboard and waits for it to load."""
        try:
            target_url = f"{SIDEGIG_TASKS_URL}?page={self.current_page}"
            logger.info(f"Navigating to Sidegig available tasks (Page {self.current_page})...")
            
            self.page.goto(target_url, timeout=30000, wait_until="domcontentloaded")
            random_delay(2, 5)
            
            # Wait for task cards to load
            self.page.wait_for_selector(SELECTORS.get("task_card", ".card"), timeout=15000)
            logger.info(f"Successfully loaded dashboard page {self.current_page}.")
            
            return True
        except TimeoutError:
            logger.error("Timeout: Failed to load tasks dashboard or task elements.")
            self.current_page = 1  # Reset so the bot doesn't keep retrying the same dead page
            try:
                debug_path = os.path.join(SCREENSHOTS_DIR, "debug_dashboard.html")
                with open(debug_path, "w", encoding="utf-8") as f:
                    f.write(self.page.content())
                logger.info(f"Dumped page HTML to {debug_path} for debugging selectors.")
                self.page.screenshot(path=os.path.join(SCREENSHOTS_DIR, "debug_dashboard.png"))
            except Exception as e:
                logger.error(f"Failed to dump debug HTML: {e}")
            return False
        except Exception as e:
            logger.error(f"Error navigating to dashboard: {e}")
            return False

    def scrape_available_tasks(self) -> List[Dict]:
        """
        Scrapes all currently visible task cards.
        Extracts title, reward, and the action button selector/element.
        """
        tasks = []
        try:
            logger.info("Scraping available tasks...")
            
            # Use specific or generic fallback from config
            card_selector = SELECTORS.get("task_card", ".card")
            title_selector = SELECTORS.get("task_title", ".card-title")
            reward_selector = SELECTORS.get("task_reward", ".badge")
            btn_selector = SELECTORS.get("task_url_button", "a.btn")
            
            # Find all task cards
            cards = self.page.locator(card_selector).all()
            logger.info(f"Found {len(cards)} task cards on page.")

            for index, card in enumerate(cards):
                # We need to extract data carefully inside a try-except
                try:
                    title_elem = card.locator(title_selector)
                    reward_elem = card.locator(reward_selector)
                    btn_elem = card.locator(btn_selector)
                    
                    if not title_elem.is_visible() or not btn_elem.is_visible():
                        continue
                        
                    title = title_elem.inner_text().strip()
                    reward = reward_elem.inner_text().strip() if reward_elem.is_visible() else "Unknown Reward"
                    href = btn_elem.get_attribute('href')
                    if not href:
                        continue
                        
                    # Filter: we only want simple tasks that require straightforward social actions
                    title_lower = title.lower()
                    
                    # Keywords that usually indicate complex tasks like signing up or downloading
                    complex_keywords = ["app tester", "daily", "tv", "download", "register", "group"]
                    # Keywords that usually indicate simple social tasks
                    simple_keywords = ["follow", "download", "like", "visit", "subscribe", "join", "view", "stream", "retweet", "share", "comment", "my website"]
                    
                    if any(complex_word in title_lower for complex_word in complex_keywords):
                        logger.debug(f"Skipping complex task based on bad keyword: '{title}'")
                        continue
                        
                    if not any(simple_word in title_lower for simple_word in simple_keywords):
                        logger.debug(f"Skipping task not matching simple 'screenshot' keywords: '{title}'")
                        continue
                    
                    tasks.append({
                        "index": index,
                        "title": title,
                        "reward": reward,
                        "url": href
                    })
                except Exception as e:
                    logger.debug(f"Skipping a task card due to parsing error: {e}")
                    continue
                    
            logger.info(f"Successfully scraped {len(tasks)} actionable tasks.")
            return tasks
            
        except Exception as e:
            logger.error(f"Fatal error scraping task cards: {e}")
            return []

    def perform_task(self, task_data: Dict) -> bool:
        """
        Opens the task, simulates a social media interaction, captures proof,
        and submits the task.
        """
        logger.info(f"Starting Task: {task_data['title']} (Reward: {task_data['reward']})")
        
        try:
            task_url = task_data['url']
            
            # Navigate to task page directly
            logger.info(f"Navigating to task page: {task_url}")
            self.page.goto(task_url)
            random_delay(3, 6) # Wait for task page to load
            task_page = self.page
            
            logger.info(f"Task details page loaded: {task_page.url}")
            
            # Click the "Open Link" button. It opens a new tab.
            logger.info("Clicking 'Open Link' button to start task...")
            
            # Using context.expect_page to capture the new tab the "Open Link" button creates
            try:
                # Find the "Open Link" button - it might be an 'a' tag or a 'button'
                # Fallback to text matching if selector isn't perfect
                open_link_btn = task_page.locator("a:has-text('Open Link'), button:has-text('Open Link')").first
                
                if open_link_btn.is_visible():
                    with self.page.context.expect_page(timeout=10000) as new_page_info:
                        open_link_btn.click()
                    
                    social_page = new_page_info.value
                    logger.info(f"Opened social media tab: {social_page.url}")
                    
                    # 1. Perform mock social action (e.g. click follow/like)
                    success = self._mock_social_action(social_page)
                    if not success:
                        logger.warning("Social action failed or timed out. Closing tab.")
                        social_page.close()
                        self.navigate_to_dashboard()
                        return False
                        
                    # 2. Capture screenshot proof
                    screenshot_path = self._capture_proof(social_page, task_data['title'])
                    
                    random_delay(1, 3)
                    social_page.close()
                    logger.info("Closed social media tab. Returned to task page.")
                else:
                    logger.warning("'Open Link' button not found. Cannot proceed with task.")
                    self.navigate_to_dashboard()
                    return False
            except Exception as e:
                logger.error(f"Failed to open social media link: {e}")
                self.navigate_to_dashboard()
                return False

            # Click "Next" button on Sidegig to reveal upload form
            logger.info("Clicking 'Next' button to reveal upload form...")
            try:
                next_btn = task_page.locator("a:has-text('Next'), button:has-text('Next')").first
                if next_btn.is_visible():
                    next_btn.click()
                    random_delay(2, 4)
                else:
                    logger.warning("'Next' button not found.")
            except Exception as e:
                logger.error(f"Error clicking 'Next' button: {e}")
            
            # 3. Submit proof to Sidegig
            if screenshot_path:
                submission_success = self._submit_proof(screenshot_path)
                if submission_success:
                    self._fetch_balance()
                return submission_success
                
            return False

        except TimeoutError:
            logger.warning(f"Timeout occurred while trying to perform task: {task_data['title']}")
            return False
        except Exception as e:
            logger.error(f"Error performing task '{task_data['title']}': {e}")
            return False

    def _fetch_balance(self) -> None:
        """
        Navigates to the wallet page, reads ONLY the total balance figure, and logs it.
        Uses JS to find the first short currency-string in a stat/card element,
        deliberately avoiding the earnings history table rows.
        Navigates back to the current task page afterwards.
        """
        try:
            current_url = self.page.url
            self.page.goto("https://app.sidegig.co/wallet", timeout=15000, wait_until="domcontentloaded")
            random_delay(1, 2)

            # Use JS to extract the balance: look for the first element whose text is a
            # short currency string (e.g. "₦1,234.56" or "$50.00") inside a heading or
            # stat/card container — NOT inside a table row, which is the earnings history.
            balance_text = self.page.evaluate("""
                () => {
                    const currencyRe = /^[\\₦$€£]?[\\d,]+(\\.\\d{1,2})?$|^[\\d,]+(\\.\\d{1,2})?\\s*[\\₦$€£]?$/;
                    // Candidate containers that hold summary stats (not table cells)
                    const containers = document.querySelectorAll(
                        'h1, h2, h3, h4, .card, .stat, [class*="balance"], [class*="wallet"], [class*="total"], [class*="amount"]'
                    );
                    for (const el of containers) {
                        // Skip anything inside a table to avoid earnings-history rows
                        if (el.closest('table, tbody, tr, td')) continue;
                        const text = el.innerText.trim();
                        // Must be short (not a paragraph) and look like a currency value
                        if (text.length < 30 && currencyRe.test(text.replace(/,/g, ''))) {
                            return text;
                        }
                    }
                    return null;
                }
            """)

            if balance_text:
                logger.info(f"💰 Current Balance: {balance_text}")
            else:
                logger.info("💰 Balance: (could not read — selector may need updating)")

            # Return to where we were
            self.page.goto(current_url, timeout=15000, wait_until="domcontentloaded")
        except Exception as e:
            logger.warning(f"Could not fetch balance: {e}")


    def _mock_social_action(self, task_page: Page) -> bool:
        """
        A placeholder for specific social media interactions.
        Since Sidegig redirects to various platforms (IG, Twitter, TikTok), 
        this function represents the logic you would inject based on URL.
        """
        url = task_page.url.lower()
        logger.info(f"Analyzing target platform: {url}")
        
        try:
            if "instagram.com" in url:
                logger.info("[Mock] Executing Instagram Follow/Like logic...")
                # E.g. task_page.locator("button:has-text('Follow')").click()
                random_delay(2, 4)
                return True
            elif "twitter.com" in url or "x.com" in url:
                logger.info("[Mock] Executing Twitter Follow/Like logic...")
                random_delay(2, 4)
                return True
            elif "tiktok.com" in url:
                logger.info("[Mock] Executing TikTok Follow/Like logic...")
                random_delay(2, 4)
                return True
            else:
                logger.info(f"[Mock] Unknown platform for URL. Simulating generic delay.")
                random_delay(3, 5)
                return True
        except Exception as e:
            logger.error(f"Error during social media interaction: {e}")
            return False

    def _capture_proof(self, task_page: Page, task_name: str) -> Optional[str]:
        """
        Takes a screenshot of the active social media page to serve as proof.
        """
        try:
            logger.info("Capturing screenshot for proof of work...")
            safe_name = "".join([c if c.isalnum() else "_" for c in task_name])
            timestamp = int(time.time())
            filename = f"proof_{safe_name}_{timestamp}.jpg"
            filepath = os.path.join(SCREENSHOTS_DIR, filename)
            
            task_page.screenshot(path=filepath, type="jpeg", quality=50, full_page=True)
            logger.info(f"Screenshot saved successfully at: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}")
            return None

    def _screenshot_to_mp4(self, screenshot_path: str) -> Optional[str]:
        """
        Converts a screenshot (JPEG/PNG) into a short MP4 video file (~5 seconds).
        Sidegig's video-proof tasks require an MP4 upload, not an image.
        """
        try:
            img = cv2.imread(screenshot_path)
            if img is None:
                logger.error(f"Could not read screenshot for MP4 conversion: {screenshot_path}")
                return None

            h, w = img.shape[:2]
            mp4_path = screenshot_path.rsplit('.', 1)[0] + '.mp4'
            
            # Use mp4v codec — widely accepted
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            fps = 24
            duration_seconds = 5
            out = cv2.VideoWriter(mp4_path, fourcc, fps, (w, h))
            
            for _ in range(fps * duration_seconds):
                out.write(img)
            out.release()
            
            logger.info(f"Generated MP4 proof video ({duration_seconds}s): {mp4_path}")
            return mp4_path

        except Exception as e:
            logger.error(f"Failed to convert screenshot to MP4: {e}")
            return None


    def _submit_proof(self, screenshot_path: str) -> bool:
        """
        Handles the Sidegig file upload input and submits the proof.
        The submit button is hidden behind a JavaScript countdown timer (default 60s) 
        and only revealed once the timer hits 0. We must wait for it.
        """
        try:
            logger.info("Attempting to upload proof to Sidegig...")
            
            submit_btn_selector = SELECTORS.get("proof_submit_button", "button[type='submit']")

            # Sidegig uses different input IDs depending on task type:
            # - Video tasks (Spotify stream): input#proof_video
            # - Image tasks (TikTok like, IG follow, etc.): input#proof_image
            # Try both and use whichever is present in the DOM.
            file_input_selector = None
            for candidate in ["input#proof_video", "input#proof_image", "input[type='file']"]:
                try:
                    self.page.wait_for_selector(candidate, timeout=5000, state="attached")
                    file_input_selector = candidate
                    logger.info(f"Detected upload input: {candidate}")
                    break
                except TimeoutError:
                    continue
            
            if not file_input_selector:
                logger.error("Could not find any file upload input on the submission form.")
                return False
            
            # If the task requires a video, convert the screenshot into a short MP4
            upload_path = screenshot_path
            if file_input_selector == "input#proof_video":
                upload_path = self._screenshot_to_mp4(screenshot_path)
                if not upload_path:
                    logger.error("Failed to generate MP4 proof video.")
                    return False

            # Using set_input_files to upload seamlessly (works even on hidden inputs)
            self.page.set_input_files(file_input_selector, upload_path)
            logger.info(f"Proof file loaded into input form: {upload_path}")
            
            # The submit button is hidden with class 'd-none' behind a JS countdown timer.
            # We bypass it by injecting JS to clear all intervals (killing the timer) and 
            # manually removing 'd-none' from the button to reveal it instantly.
            logger.info("Bypassing JS countdown timer via page.evaluate()...")
            self.page.evaluate("""
                // Kill all running JS intervals (stops the countdown)
                let id = window.setInterval(function(){}, 9999);
                while (id--) { window.clearInterval(id); }
                // Reveal the submit button immediately
                const btn = document.getElementById('task_submit_btn');
                if (btn) { btn.classList.remove('d-none'); }
                // Also hide the progress bar div to clean up
                const counter = document.getElementById('time-counter');
                if (counter) { counter.classList.add('d-none'); }
            """)
            logger.info("Timer bypassed — submit button should now be visible.")

            # Solve the CAPTCHA on the submission form before clicking submit
            from captcha_solver import CaptchaSolver
            captcha_solver = CaptchaSolver(self.page)
            if not captcha_solver.solve(timeout=7000):
                logger.error("CAPTCHA on submission form was unrecoverable.")
                return False
                
            # Click submit
            random_delay(0.5, 1.5)
            self.page.locator(submit_btn_selector).click()
            logger.info("Submit button clicked.")
            
            random_delay(2, 4)
            return True
            
        except TimeoutError:
             logger.warning("Timeout finding upload form elements. Selectors might need updating in config.py")
             try:
                 debug_path = os.path.join(SCREENSHOTS_DIR, "debug_upload.html")
                 with open(debug_path, "w", encoding="utf-8") as f:
                     f.write(self.page.content())
                 logger.info(f"Dumped upload page HTML to {debug_path} for debugging selectors.")
             except Exception as e:
                 pass
             return False
        except Exception as e:
            logger.error(f"Error uploading proof: {e}")
            return False

