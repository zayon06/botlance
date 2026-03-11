import argparse
import sys
import logging
from dotenv import load_dotenv
import time
from config import SCREENSHOTS_DIR

from browser_manager import BrowserManager
from task_manager import TaskManager
from session_manager import SessionManager
from captcha_solver import CaptchaSolver
from utils import speed_manager, random_delay

# Load environment variables from .env file
load_dotenv()

# Format the logging clearly
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("MainControl")


def banner():
    print("""
    ===================================================
      [SIDEGIG] SIDEGIG PLAYWRIGHT WORKER (Anti-Detect mode)
    ===================================================
    """)

def main():
    parser = argparse.ArgumentParser(description="Sidegig Automation Framework")
    parser.add_argument("--speed", type=float, default=1.0, help="Global speed multiplier (e.g. 1.5 is 50% slower, 0.5 is twice as fast)")
    parser.add_argument("--headless", action="store_true", help="Launch local browser in headless mode (ignored if using CDP)")
    parser.add_argument("--breaks", type=int, default=15, help="Number of tasks before taking a long human break")
    args = parser.parse_args()

    # Apply configuration
    speed_manager.multiplier = args.speed
    
    banner()
    logger.info("Initializing Framework...")

    brain = BrowserManager()
    main_page = None
    
    try:
        # Start browser
        main_page = brain.start(headless=args.headless)
        
        # Initialize sub-managers
        task_manager = TaskManager(main_page, brain)
        session_tracker = SessionManager(tasks_before_break=args.breaks, break_min_mins=5.0, break_max_mins=15.0)
        captcha_solver = CaptchaSolver(main_page)

        # Auto-login if not already logged in
        if not brain.ensure_logged_in():
            logger.critical("Could not log in to Sidegig. Check credentials in .env. Exiting.")
            return

        logger.info("Configuration complete. Entering main task loop.")
        
        while True:
            try:
                # 1. Check for CAPTCHA anywhere. If unrecoverable, we stop.
                if not captcha_solver.solve():
                    logger.error("CAPTCHA iteration unrecoverable (User aborted manual fallback or logic failed). Stopping worker.")
                    break
                
                # 2. Navigate Dashboard & Load tasks
                if not task_manager.navigate_to_dashboard():
                    logger.warning("Failed to load dashboard properly. Will retry shortly...")
                    random_delay(10, 20)
                    continue

                # 3. Scrape tasks
                tasks = task_manager.scrape_available_tasks()
                
                if not tasks:
                    logger.info("No active tasks found on this page. Resetting to page 1 and waiting...")
                    task_manager.current_page = 1
                    random_delay(30, 60)
                    continue
                    
                # 4. Execute Tasks Sequentially
                for task in tasks:
                    # Double check captcha before clicking a task just in case Sidegig injected one dynamically
                    if not captcha_solver.solve():
                        logger.error("Aborted task sequence to handle unrecoverable CAPTCHA.")
                        break

                    success = task_manager.perform_task(task)
                    
                    if success:
                        logger.info(f"Task '{task['title']}' completed successfully.")
                        session_tracker.record_task_completion()
                    else:
                        logger.warning(f"Task '{task['title']}' was skipped or failed. Continuing...")

                    # Delay between iterating through multiple task cards
                    random_delay(5, 10)
                
                # If we've finished the currently loaded tasks on this page, advance to the next page
                logger.info(f"Completed batch of tasks on page {task_manager.current_page}.")
                task_manager.current_page += 1
                random_delay(15, 30)
                
            except KeyboardInterrupt:
                logger.info("\nUser triggered KeyboardInterrupt. Gracefully shutting down...")
                break
            except Exception as e:
                logger.error(f"Critical error in main loop: {e}")
                logger.info("Waiting 10s before retry to avoid rapid loop crashing...")
                time.sleep(10)

    except Exception as e:
         logger.critical(f"Failed to start framework: {e}")
    finally:
        logger.info("Initiating browser shutdown sequence...")
        brain.close()
        logger.info("Shutdown complete.")


if __name__ == "__main__":
    main()
