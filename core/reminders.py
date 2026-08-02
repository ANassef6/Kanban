import os
import time
import threading
import logging
import pygame
from datetime import datetime
try:
    from plyer import notification
except Exception:
    class _NoopNotifier:
        def notify(self, *args, **kwargs):
            pass
    notification = _NoopNotifier()
from core.database import get_all_tasks, update_task_last_notified

logger = logging.getLogger(__name__)

# Path to your notification sound file
# You can replace 'assets/notification.wav' with your preferred sound file
SOUND_PATH = os.path.abspath("assets/notification.wav")

# Initialize pygame mixer for audio
try:
    pygame.mixer.init()
    # Load sound only once to save resources
    notification_sound = pygame.mixer.Sound(SOUND_PATH)
    logger.info(f"Audio engine initialized. Sound loaded from: {SOUND_PATH}")
except Exception as e:
    logger.error(f"Failed to initialize audio engine: {e}")
    notification_sound = None

class ReminderEngine:
    def __init__(self):
        self.running = False
        self.thread = None
        self.stop_event = threading.Event()

    def trigger_notification(self, task_title):
        try:
            # 1. Desktop Notification
            notification.notify(
                title="Kanban Reminder",
                message=f"Task Due: {task_title}",
                app_name="Kanban Board",
                timeout=10
            )
            
            # 2. Audio Alert
            if notification_sound:
                notification_sound.play()
                logger.info(f"Audio alert played for: {task_title}")
            else:
                logger.warning("Notification sent, but no sound file was found at the specified path.")
            
            logger.info(f"Notification sent for: {task_title}")
        except Exception as e:
            logger.error(f"Failed to send notification: {e}")

    def check_reminders(self):
        while self.running:
            tasks = get_all_tasks()
            now = datetime.now()
            for task in tasks:
                # task mapping based on database.py:
                # id(0), title(1), desc(2), col_id(3), pos(4), due(5), interval(6), last_notif(7)
                reminder_interval = task[6]
                last_notified_str = task[7]

                if reminder_interval <= 0:
                    continue

                should_notify = False
                if last_notified_str:
                    try:
                        last_notified = datetime.fromisoformat(last_notified_str)
                        if (now - last_notified).total_seconds() >= reminder_interval * 60:
                            should_notify = True
                    except ValueError:
                        logger.error(f"Error parsing last_notified timestamp for task {task[0]}")
                        should_notify = True
                else:
                    should_notify = True

                if should_notify:
                    self.trigger_notification(task[1])
                    update_task_last_notified(task[0], now)

            # Sleep for up to 30 seconds, but exit quickly if the app is closing.
            if self.stop_event.wait(30):
                break

    def start(self):
        if not self.running:
            self.running = True
            self.stop_event.clear()
            self.thread = threading.Thread(target=self.check_reminders, daemon=True)
            self.thread.start()
            logger.info("Reminder engine started.")

    def stop(self):
        self.running = False
        self.stop_event.set()
        if self.thread:
            self.thread.join()
            logger.info("Reminder engine stopped.")
