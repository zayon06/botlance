import time
import logging
from utils import random_delay

logger = logging.getLogger(__name__)

class SessionManager:
    """
    Tracks completed tasks and triggers long breaks to mimic human working patterns.
    """
    
    def __init__(self, tasks_before_break: int = 15, break_min_mins: float = 5.0, break_max_mins: float = 15.0):
        """
        Args:
            tasks_before_break (int): Number of tasks to complete before taking a long break.
            break_min_mins (float): Minimum duration of long break in minutes.
            break_max_mins (float): Maximum duration of long break in minutes.
        """
        self.tasks_before_break = tasks_before_break
        self.break_min_mins = break_min_mins
        self.break_max_mins = break_max_mins
        
        self.tasks_completed_session = 0
        self.total_tasks_completed = 0
        
    def record_task_completion(self) -> None:
        """
        Call this every time a task successfully completes.
        If the threshold is reached, triggers a long break.
        """
        self.tasks_completed_session += 1
        self.total_tasks_completed += 1
        
        logger.info(f"Task completed. Session count: {self.tasks_completed_session}/{self.tasks_before_break} "
                    f"(Total lifetime: {self.total_tasks_completed})")
        
        if self.tasks_completed_session >= self.tasks_before_break:
            self._trigger_long_break()
            
    def _trigger_long_break(self) -> None:
        """
        Pauses execution for a long duration.
        """
        # Convert minutes to seconds for sleep mechanism
        min_sec = self.break_min_mins * 60
        max_sec = self.break_max_mins * 60
        
        logger.info(f"Target threshold reached ({self.tasks_before_break} tasks). Initiating long break...")
        
        # We reuse random_delay here but typically we want real minutes even if speed multiplier is 1.0.
        # This will scale with multiplier if speed is adjusted, which is fine for testing.
        random_delay(min_sec, max_sec)
        
        logger.info("Long break finished. Resuming tasks...")
        # Reset session count
        self.tasks_completed_session = 0
        
    def reset_session(self) -> None:
        """
        Manually reset the session counter.
        """
        self.tasks_completed_session = 0
        logger.info("Session counter manually reset.")
