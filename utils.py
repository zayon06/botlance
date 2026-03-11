import random
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class GlobalSpeed:
    """
    Manages global speed multiplier to easily make the bot slower or faster overall.
    1.0 is default/normal speed.
    2.0 means 2x delay (slower).
    0.5 means half delay (faster).
    """
    def __init__(self, multiplier: float = 1.0):
        self._multiplier = multiplier

    @property
    def multiplier(self) -> float:
        return self._multiplier

    @multiplier.setter
    def multiplier(self, value: float):
        if value <= 0:
            raise ValueError("Multiplier must be positive")
        self._multiplier = value
        logger.info(f"Global speed multiplier set to: {self._multiplier}x")

# Global instance for easy import and access
speed_manager = GlobalSpeed(multiplier=1.0)


def random_delay(min_sec: float = 2.0, max_sec: float = 5.0) -> None:
    """
    Sleeps for a random amount of time between min_sec and max_sec, 
    scaled by the global speed multiplier.
    
    Args:
        min_sec (float): Minimum base delay in seconds.
        max_sec (float): Maximum base delay in seconds.
    """
    # Ensure min <= max
    min_sec, max_sec = min(min_sec, max_sec), max(min_sec, max_sec)
    
    # Calculate base delay
    base_delay = random.uniform(min_sec, max_sec)
    
    # Apply global multiplier
    final_delay = base_delay * speed_manager.multiplier
    
    logger.debug(f"Sleeping for {final_delay:.2f} seconds (Multiplier: {speed_manager.multiplier}x)")
    time.sleep(final_delay)


def human_typing_delay() -> None:
    """
    Small random delay between keystrokes to mimic human typing.
    Usually around 0.05 to 0.2 seconds.
    """
    base_delay = random.uniform(0.05, 0.2)
    final_delay = base_delay * speed_manager.multiplier
    time.sleep(final_delay)
