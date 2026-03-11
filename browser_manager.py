import logging
import random
from typing import Tuple, Optional
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page, Playwright
from playwright_stealth import Stealth

from config import USER_DATA_DIR, DEFAULT_USER_AGENT, CDP_URL
from utils import random_delay

logger = logging.getLogger(__name__)

class BrowserManager:
    """
    Manages Playwright browser instance, context, and pages.
    Handles anti-detect integrations or local stealth Chromium launches.
    """
    def __init__(self):
        self._playwright_context_mgr = sync_playwright()
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        
    def start(self, headless: bool = False) -> Page:
        """
        Starts the browser, creates a context, and opens a new page.
        Applies stealth and custom user agent if launching locally.
        Connects via CDP if CDP_URL is set in config.
        """
        self.playwright = self._playwright_context_mgr.__enter__()
        
        if CDP_URL:
            logger.info(f"Connecting to existing Anti-Detect browser at {CDP_URL}...")
            # Connect over CDP
            self.browser = self.playwright.chromium.connect_over_cdp(CDP_URL)
            self.context = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
            self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
            logger.info("Successfully connected to Anti-Detect browser.")
        else:
            logger.info("Launching local Chromium browser...")
            
            # Browser args to combat automation detection
            args = [
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-infobars',
                '--disable-blink-features=AutomationControlled',
                '--window-position=0,0',
                '--ignore-certifcate-errors',
                '--ignore-certifcate-errors-spki-list'
            ]
            
            # Using launch_persistent_context directly instead of launch -> new_context 
            # to maintain session cookies in USER_DATA_DIR.
            self.context = self.playwright.chromium.launch_persistent_context(
                user_data_dir=USER_DATA_DIR,
                headless=headless,
                args=args,
                user_agent=DEFAULT_USER_AGENT,
                viewport={'width': random.randint(1280, 1920), 'height': random.randint(720, 1080)},
                device_scale_factor=1,
                has_touch=False,
                is_mobile=False,
                accept_downloads=True,
                color_scheme='dark'
            )
            
            self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
            
            # Apply Stealth
            logger.info("Applying playwright-stealth to evade bot detection...")
            Stealth().apply_stealth_sync(self.page)
            
            logger.info("Local browser launched successfully.")
            
        return self.page

    def new_tab(self) -> Page:
        """
        Opens a new tab (page) within the current context.
        Applies stealth if not using CDP.
        """
        if not self.context:
            raise RuntimeError("Browser context not initialized.")
            
        new_page = self.context.new_page()
        if not CDP_URL:
            Stealth().apply_stealth_sync(new_page)
            
        return new_page
        
    def close_tab(self, page: Page) -> None:
        """
        Closes a specific tab.
        """
        try:
            page.close()
            logger.debug("Closed tab successfully.")
        except Exception as e:
            logger.warning(f"Failed to close tab: {e}")

    def close(self) -> None:
        """
        Properly closes contexts and ends the Playwright session.
        """
        logger.info("Closing BrowserManager down...")
        try:
            if self.context:
                self.context.close()
            # If we connected via CDP, closing the browser object might actually close the anti-detect profile.
            # Usually, we just close the playwright connection.
            if self.browser and not CDP_URL:
                self.browser.close()
                
            self._playwright_context_mgr.__exit__(None, None, None)
            logger.info("Clean exit successful.")
        except Exception as e:
            logger.error(f"Error during browser teardown: {e}")
