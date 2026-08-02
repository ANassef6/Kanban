import os
import sqlite3
from datetime import datetime
import logging
import shutil

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Store the database file in the project root so it moves with the workspace
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "kanban.db")

def init_db():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Create Columns Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS columns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                order_index INTEGER DEFAULT 0
            )
        ''')
        
        # Create Tasks Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                column_id INTEGER,
                position INTEGER DEFAULT 0,
                due_date DATETIME,
                reminder_interval INTEGER DEFAULT 0,
                last_notified DATETIME,
                is_completed BOOLEAN DEFAULT 0,
                is_deleted BOOLEAN DEFAULT 0,
                priority TEXT CHECK(priority IN ('Low', 'Medium', 'High', 'Urgent')) DEFAULT 'Medium',
                is_recurring BOOLEAN DEFAULT 0,
                recurring_type TEXT CHECK(recurring_type IN ('Daily', 'Weekly', 'Monthly')) DEFAULT NULL,
                tags TEXT,
                created_at DATETIME,
                deleted_at DATETIME,
                FOREIGN KEY (column_id) REFERENCES columns (id)
            )
        ''')
        cursor.execute("PRAGMA table_info(tasks)")
        columns_info = cursor.fetchall()
        column_names = [col[1] for col in columns_info]
        if 'is_deleted' not in column_names:
            cursor.execute("ALTER TABLE tasks ADD COLUMN is_deleted BOOLEAN DEFAULT 0")
        if 'deleted_at' not in column_names:
            cursor.execute("ALTER TABLE tasks ADD COLUMN deleted_at DATETIME")
        
        # Seed initial columns if empty
        cursor.execute("SELECT COUNT(*) FROM columns")
        if cursor.fetchone()[0] == 0:
            initial_cols = [("To Do", 0), ("In Progress", 1), ("Done", 2)]
            cursor.executemany("INSERT INTO columns (title, order_index) VALUES (?, ?)", initial_cols)
            
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")

def add_task(title, description, column_id=1, position=0, due_date=None,
               reminder_interval=0, priority='Medium', is_recurring=False,
               recurring_type=None, tags=""):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO tasks (title, description, column_id, position, due_date,
                            reminder_interval, priority, is_recurring, recurring_type, tags, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (title, description, column_id, position, due_date,
               reminder_interval, priority, is_recurring, recurring_type, tags, datetime.now()))
        conn.commit()
        conn.close()
        logger.info(f"DEBUG: Successfully added task '{title}' to column_id {column_id}")
        return cursor.lastrowid
    except Exception as e:
        logger.error(f"DEBUG: Failed to add task: {e}")
        raise e

def get_all_tasks():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT tasks.*, columns.title as col_title 
        FROM tasks 
        JOIN columns ON tasks.column_id = columns.id 
        WHERE tasks.is_deleted = 0
        ORDER BY columns.order_index, tasks.position
    """)
    rows = cursor.fetchall()
    logger.info(f"DEBUG: Retrieved {len(rows)} tasks from database")
    conn.close()
    return rows


def get_deleted_tasks():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, description, priority, due_date, deleted_at FROM tasks WHERE is_deleted = 1 ORDER BY deleted_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def restore_task(task_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE tasks SET is_deleted = 0, deleted_at = NULL WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()


def permanently_delete_task(task_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()


def get_columns():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, title FROM columns ORDER BY order_index")
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_task_by_id(task_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def update_task(task_id, title, description, column_id, position, due_date=None,
               reminder_interval=0, priority='Medium', is_recurring=False,
               recurring_type=None, tags=""):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE tasks 
            SET title=?, description=?, column_id=?, position=?, due_date=?, 
                reminder_interval=?, priority=?, is_recurring=?, recurring_type=?, tags=?
            WHERE id=?
        ''', (title, description, column_id, position, due_date,
               reminder_interval, priority, is_recurring, recurring_type, tags, task_id))
        conn.commit()
        conn.close()
        logger.info(f"DEBUG: Successfully updated task {task_id}")
    except Exception as e:
        logger.error(f"DEBUG: Failed to update task {task_id}: {e}")
        raise e

def update_task_position(task_id, new_position, column_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET position = ?, column_id = ? WHERE id = ?", (new_position, column_id, task_id))
        conn.commit()
        conn.close()
        logger.info(f"DEBUG: Updated task {task_id} position to {new_position} in column {column_id}")
    except Exception as e:
        logger.error(f"DEBUG: Failed to update position for task {task_id}: {e}")


def update_task_last_notified(task_id, timestamp=None):
    try:
        if timestamp is None:
            timestamp = datetime.now()
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE tasks SET last_notified = ? WHERE id = ?",
            (timestamp, task_id)
        )
        conn.commit()
        conn.close()
        logger.info(f"DEBUG: Updated last_notified for task {task_id} to {timestamp}")
    except Exception as e:
        logger.error(f"DEBUG: Failed to update last_notified for task {task_id}: {e}")

def delete_task(task_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE tasks SET is_deleted = 1, deleted_at = ? WHERE id = ?", (datetime.now(), task_id))
    conn.commit()
    conn.close()


BACKUP_RETENTION_DAYS = 30


def create_backup(dest_dir=None, retain_days=None):
    try:
        if dest_dir is None:
            dest_dir = os.path.join(PROJECT_ROOT, "backups")
        os.makedirs(dest_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = os.path.join(dest_dir, f"kanban_{timestamp}.db")
        shutil.copy2(DB_PATH, dest_path)
        logger.info(f"Database backup created at: {dest_path}")
        # prune older backups according to retention policy
        try:
            if retain_days is None:
                retain_days = BACKUP_RETENTION_DAYS
            prune_backups(dest_dir, max_keep=None, retain_days=retain_days)
        except Exception:
            pass
        return dest_path
    except Exception as e:
        logger.error(f"Failed to create database backup: {e}")
        return None


def prune_backups(dest_dir=None, max_keep=7, retain_days=None):
    """Prune old backup files in dest_dir.

    If `max_keep` is provided (int), keep that many newest files.
    If `retain_days` is provided (int), remove files older than that many days.
    If both provided, both constraints apply (older than days OR beyond max_keep will be removed).
    """
    if dest_dir is None:
        dest_dir = os.path.join(PROJECT_ROOT, "backups")
    if not os.path.isdir(dest_dir):
        return
    files = [f for f in os.listdir(dest_dir) if f.startswith("kanban_") and f.endswith(".db")]
    if not files:
        return
    files_full = [(os.path.join(dest_dir, f), os.path.getmtime(os.path.join(dest_dir, f))) for f in files]
    # sort by modification time descending (newest first)
    files_full.sort(key=lambda x: x[1], reverse=True)

    to_remove = []
    # apply retain_days
    if retain_days is not None:
        cutoff = datetime.now().timestamp() - (retain_days * 24 * 3600)
        for path, mtime in files_full:
            if mtime < cutoff:
                to_remove.append((path, mtime))

    # apply max_keep
    if max_keep is not None and len(files_full) > max_keep:
        excess = files_full[max_keep:]
        for path, mtime in excess:
            if (path, mtime) not in to_remove:
                to_remove.append((path, mtime))

    for path, _ in to_remove:
        try:
            os.remove(path)
            logger.info(f"Pruned old backup: {path}")
        except Exception as e:
            logger.error(f"Failed to remove old backup {path}: {e}")


def restore_backup(backup_path):
    """Restore the given backup file by replacing the active DB. Returns True on success."""
    try:
        if not os.path.isfile(backup_path):
            logger.error(f"Backup not found: {backup_path}")
            return False
        # make a quick backup of current DB
        current_copy = os.path.join(PROJECT_ROOT, f"kanban_before_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
        try:
            shutil.copy2(DB_PATH, current_copy)
            logger.info(f"Current DB backed up to {current_copy}")
        except Exception:
            pass
        shutil.copy2(backup_path, DB_PATH)
        logger.info(f"Restored database from {backup_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to restore backup {backup_path}: {e}")
        return False
