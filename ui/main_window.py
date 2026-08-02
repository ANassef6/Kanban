import os
import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QFrame, QScrollArea, QSizePolicy, QDialog, QMessageBox, QGridLayout
)
from PyQt6.QtCore import Qt, QTimer

# Ensure the project root is on sys.path when running ui/main_window.py directly.
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from core.database import (
    init_db,
    get_all_tasks,
    get_columns,
    get_task_by_id,
    update_task_position,
    delete_task as db_delete_task,
    get_deleted_tasks,
    restore_task,
    permanently_delete_task,
    create_backup,
    update_task,
    add_task,
)
from core.reminders import ReminderEngine
from ui.task_dialog import TaskDialog
from ui.task_card import TaskCard


class KanbanColumn(QFrame):
    def __init__(self, title, column_id, on_drop):
        super().__init__()
        self.column_id = column_id
        self.on_drop = on_drop
        self.setAcceptDrops(True)
        self.setMinimumWidth(320)
        self.setStyleSheet(
            "QFrame { background-color: #1f1f26; border: 1px solid #333; border-radius: 15px; padding: 10px; }"
            "QFrame:hover { background-color: #292934; }"
        )

        col_layout = QVBoxLayout(self)
        col_layout.setContentsMargins(12, 12, 12, 12)
        col_layout.setSpacing(10)

        title_label = QLabel(f"<b style='font-size: 18px;'>{title}</b>")
        title_label.setStyleSheet("color: #ffffff;")
        title_label.setFixedHeight(40)
        col_layout.addWidget(title_label)

        tasks_widget = QWidget()
        tasks_widget.setStyleSheet("background: transparent;")
        tasks_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.tasks_container = QVBoxLayout(tasks_widget)
        self.tasks_container.setContentsMargins(0, 0, 0, 0)
        self.tasks_container.setSpacing(10)
        self.tasks_container.setAlignment(Qt.AlignmentFlag.AlignTop)

        col_layout.addWidget(tasks_widget)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.accept()

    def dropEvent(self, event):
        try:
            task_id = int(event.mimeData().text())
            self.on_drop(task_id, self.column_id)
            event.acceptProposedAction()
        except Exception as e:
            print(f"Drop failed: {e}")


class KanbanBoard(QWidget):
    def __init__(self):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(12)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.message_label = QLabel("")
        self.message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message_label.setStyleSheet("color: #f4b400; font-size: 14px; padding: 8px;")
        self.message_label.setVisible(False)
        self.layout.addWidget(self.message_label)

        self.columns_widget = QWidget()
        self.columns_layout = QHBoxLayout(self.columns_widget)
        self.columns_layout.setSpacing(20)
        self.columns_layout.setContentsMargins(0, 0, 0, 0)
        self.columns_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.layout.addWidget(self.columns_widget)

        self.columns = []
        self.refresh_tasks()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def refresh_tasks(self, search_term=""):
        # Clear existing tasks from each scroll area container
        for _, column in self.columns:
            while column.tasks_container.count():
                item = column.tasks_container.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.setParent(None)
                    widget.deleteLater()

        col_titles = [("To Do", 1), ("In Progress", 2), ("Done", 3)]
        # Only build columns if they don't exist yet
        if not self.columns:
            for title, column_id in col_titles:
                column = KanbanColumn(title, column_id, self.handle_drop)
                self.columns_layout.addWidget(column)
                self.columns.append((column_id, column))

        tasks = get_all_tasks()
        if search_term:
            search_lower = search_term.lower().strip()
            tasks = [task for task in tasks if search_lower in (task[1] or "").lower() or search_lower in (task[12] or "").lower()]

        cards_added = 0
        for task in tasks:
            col_id = task[3]
            card = TaskCard(
                task[0], task[1], task[2], task[9], task[12], task[5],
                delete_callback=self.delete_task,
                edit_callback=self.edit_task,
            )
            for column_id, column in self.columns:
                if column_id == col_id:
                    column.tasks_container.addWidget(card)
                    cards_added += 1
                    break

        if cards_added == 0:
            self.message_label.setText(
                "No matching tasks found." if search_term else "No tasks to display. Add a new task to get started."
            )
            self.message_label.setVisible(True)
        else:
            self.message_label.setVisible(False)

    def handle_drop(self, task_id, column_id):
        # capture previous state for undo
        prev = get_task_by_id(task_id)
        prev_col = prev[3] if prev else None
        prev_pos = prev[4] if prev else None
        update_task_position(task_id, 0, column_id)
        self.refresh_tasks()
        # register undo (move)
        try:
            self._last_action = {"type": "move", "task_id": task_id, "before": {"column_id": prev_col, "position": prev_pos}}
        except Exception:
            pass

    def delete_task(self, task_id):
        # soft-delete the task and register undo on the main window
        db_delete_task(task_id)
        self.refresh_tasks()
        try:
            win = self.window()
            if hasattr(win, '_last_action'):
                win._last_action = {"type": "soft_delete", "task_id": task_id}
        except Exception:
            pass
        # show toast with undo option
        self.show_toast("Task deleted", duration=5000, with_undo=True)

    def edit_task(self, task_id):
        task = get_task_by_id(task_id)
        if not task:
            self.show_toast("Task not found")
            return

        dialog = TaskDialog(self, task=task)
        if dialog.exec():
            self.refresh_tasks()

    def show_toast(self, message, duration=2000, with_undo=False):
        # Delegate to window-level toast if available
        try:
            win = self.window()
            if hasattr(win, "show_toast") and win is not None:
                win.show_toast(message, duration=duration, with_undo=with_undo)
                return
        except Exception:
            pass
        # Fallback simple label toast
        toast = QLabel(message, self)
        toast.setStyleSheet(
            "QLabel { background-color: rgba(50, 50, 50, 230); color: white; padding: 10px 14px; border-radius: 10px; }"
        )
        toast.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        toast.setWindowFlag(Qt.WindowType.ToolTip)
        toast.adjustSize()
        toast.move((self.width() - toast.width()) // 2, self.height() - toast.height() - 40)
        toast.show()

        QTimer.singleShot(duration, toast.close)
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pro Kanban Board")
        self.resize(1200, 800)

        init_db()
        # create a repository-local backup on startup
        try:
            create_backup()
        except Exception:
            pass

        # last action stored for undo (type, task_id)
        self._last_action = None

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)

        # Header
        header_layout = QHBoxLayout()
        title_label = QLabel("Kanban Workflow")
        title_label.setStyleSheet("font-size: 32px; font-weight: bold; color: #ffffff;")

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search tasks by title or tags...")
        self.search_input.setStyleSheet(
            "QLineEdit { background-color: #2a2a33; color: #e5e5e5; border: 1px solid #444; border-radius: 8px; padding: 8px; }"
            "QLineEdit:focus { border-color: #5f9ea0; }"
        )
        self.search_input.setFixedWidth(320)
        self.search_input.textChanged.connect(self.on_search_text_changed)

        self.trash_btn = QPushButton("🗑️ Trash")
        self.trash_btn.setStyleSheet(
            "QPushButton { background-color: #8b5cf6; color: white; padding: 10px 16px; font-size: 14px; font-weight: bold; border-radius: 8px; }"
            "QPushButton:hover { background-color: #7c3aed; }"
        )
        self.trash_btn.clicked.connect(self.open_trash)

        self.add_task_btn = QPushButton("+ Add Task")
        self.add_task_btn.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; padding: 12px 24px; font-size: 14px; font-weight: bold; border-radius: 8px; }"
            "QPushButton:hover { background-color: #45a049; }"
        )
        self.add_task_btn.clicked.connect(self.open_add_task)

        header_layout.addWidget(title_label)
        header_layout.addSpacing(24)
        header_layout.addWidget(self.search_input)
        header_layout.addStretch()
        header_layout.addWidget(self.trash_btn)
        self.backups_btn = QPushButton("Backups")
        self.backups_btn.setStyleSheet(
            "QPushButton { background-color: #6b7280; color: white; padding: 10px 12px; border-radius: 8px; }"
        )
        self.backups_btn.clicked.connect(self.open_backups)
        header_layout.addWidget(self.backups_btn)
        header_layout.addWidget(self.add_task_btn)
        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setStyleSheet(
            "QPushButton { background-color: #374151; color: white; padding: 10px 12px; border-radius: 8px; }"
        )
        self.settings_btn.clicked.connect(self.open_settings)
        header_layout.addWidget(self.settings_btn)
        main_layout.addLayout(header_layout)

        # Board wrapped in scroll area
        board_container = QWidget()
        board_layout = QVBoxLayout(board_container)
        board_layout.setContentsMargins(0, 0, 0, 0)
        board_layout.setSpacing(0)

        self.board = KanbanBoard()
        board_layout.addWidget(self.board)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(board_container)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        main_layout.addWidget(scroll_area)

        self.reminder_engine = ReminderEngine()
        self.reminder_engine.start()
        # load config and start scheduled backups
        try:
            from core.config import load_config
            cfg = load_config()
            interval = int(cfg.get("backup_interval_minutes", 1440))
            self._backup_timer = QTimer(self)
            self._backup_timer.timeout.connect(lambda: create_backup())
            # interval in ms
            self._backup_timer.start(max(60, interval) * 60 * 1000)
        except Exception:
            self._backup_timer = None

        self.apply_theme()

    def open_add_task(self):
        dialog = TaskDialog(self)
        if dialog.exec():
            self.board.refresh_tasks(self.search_input.text())

    def on_search_text_changed(self, text):
        self.board.refresh_tasks(text)

    def open_trash(self):
        trash_dialog = QDialog(self)
        trash_dialog.setWindowTitle("Trash")
        trash_dialog.setMinimumSize(600, 400)

        layout = QVBoxLayout(trash_dialog)
        trash_list = QListWidget()
        trash_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)

        deleted_tasks = get_deleted_tasks()
        for task in deleted_tasks:
            title = task[1]
            description = task[2] or ""
            priority = task[3] or "Medium"
            due_date = task[4] or "No due date"
            deleted_at = task[5] or ""
            preview = description if len(description) <= 40 else description[:40].rstrip() + "..."
            item_text = f"{title} [{priority}] — {due_date} — deleted {deleted_at}"
            if preview:
                item_text += f" — {preview}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, task[0])
            trash_list.addItem(item)

        btn_layout = QHBoxLayout()
        restore_btn = QPushButton("Restore")
        delete_forever_btn = QPushButton("Delete Forever")
        restore_all_btn = QPushButton("Restore All")
        delete_all_btn = QPushButton("Delete All")
        close_btn = QPushButton("Close")

        restore_btn.clicked.connect(lambda: self._restore_selected_task(trash_list))
        delete_forever_btn.clicked.connect(lambda: self._delete_selected_task(trash_list))
        restore_all_btn.clicked.connect(lambda: self._restore_all_tasks(trash_list))
        delete_all_btn.clicked.connect(lambda: self._delete_all_tasks(trash_list))
        close_btn.clicked.connect(trash_dialog.close)

        btn_layout.addWidget(restore_btn)
        btn_layout.addWidget(delete_forever_btn)
        btn_layout.addWidget(restore_all_btn)
        btn_layout.addWidget(delete_all_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)

        layout.addWidget(trash_list)
        layout.addLayout(btn_layout)

        trash_dialog.exec()
        self.board.refresh_tasks(self.search_input.text())

    def open_backups(self):
        from core.database import restore_backup
        backups_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'backups')
        dlg = QDialog(self)
        dlg.setWindowTitle('Backups')
        dlg.setMinimumSize(600, 400)
        layout = QVBoxLayout(dlg)
        listw = QListWidget()
        if os.path.isdir(backups_dir):
            for fn in sorted(os.listdir(backups_dir), reverse=True):
                if fn.endswith('.db'):
                    item = QListWidgetItem(fn)
                    item.setData(Qt.ItemDataRole.UserRole, os.path.join(backups_dir, fn))
                    listw.addItem(item)

        btn_restore = QPushButton('Restore Selected')
        btn_delete = QPushButton('Delete Selected')
        btn_close = QPushButton('Close')

        def do_restore():
            items = listw.selectedItems()
            if not items:
                QMessageBox.information(dlg, 'Restore', 'Select a backup to restore.')
                return
            path = items[0].data(Qt.ItemDataRole.UserRole)
            answer = QMessageBox.question(self, 'Restore Backup', f'Restore from {os.path.basename(path)}? Current DB will be backed up automatically.', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                ok = restore_backup(path)
                if ok:
                    QMessageBox.information(self, 'Restore', 'Database restored. Restart the app to see changes.')
                else:
                    QMessageBox.critical(self, 'Restore', 'Failed to restore backup.')

        def do_delete():
            items = listw.selectedItems()
            if not items:
                QMessageBox.information(dlg, 'Delete', 'Select backups to delete.')
                return
            for it in items:
                p = it.data(Qt.ItemDataRole.UserRole)
                try:
                    os.remove(p)
                except Exception:
                    pass
            # refresh list
            for it in items:
                listw.takeItem(listw.row(it))

        btn_restore.clicked.connect(do_restore)
        btn_delete.clicked.connect(do_delete)
        btn_close.clicked.connect(dlg.close)

        hl = QHBoxLayout()
        hl.addWidget(btn_restore)
        hl.addWidget(btn_delete)
        hl.addStretch()
        hl.addWidget(btn_close)

        layout.addWidget(listw)
        layout.addLayout(hl)
        dlg.exec()

    def open_settings(self):
        from core.config import load_config, save_config
        dlg = QDialog(self)
        dlg.setWindowTitle('Settings')
        dlg.setMinimumSize(420, 200)
        layout = QVBoxLayout(dlg)
        cfg = load_config()
        from PyQt6.QtWidgets import QFormLayout, QSpinBox
        form = QFormLayout()
        retention = QSpinBox(); retention.setRange(1, 3650); retention.setValue(int(cfg.get('backup_retention_days', 30)))
        interval = QSpinBox(); interval.setRange(1, 60*24*30); interval.setValue(int(cfg.get('backup_interval_minutes', 1440)))
        form.addRow('Backup retention (days):', retention)
        form.addRow('Backup interval (minutes):', interval)
        layout.addLayout(form)
        btn_layout = QHBoxLayout(); save_btn = QPushButton('Save'); cancel_btn = QPushButton('Cancel')
        btn_layout.addStretch(); btn_layout.addWidget(save_btn); btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        def do_save():
            cfg['backup_retention_days'] = int(retention.value())
            cfg['backup_interval_minutes'] = int(interval.value())
            save_config(cfg)
            QMessageBox.information(dlg, 'Settings', 'Settings saved. Changes to schedule apply after restart.')
            dlg.close()

        save_btn.clicked.connect(do_save)
        cancel_btn.clicked.connect(dlg.close)
        dlg.exec()

    def _restore_selected_task(self, trash_list):
        selected_items = trash_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Restore", "Select one or more tasks to restore.")
            return
        for selected_item in selected_items:
            task_id = selected_item.data(Qt.ItemDataRole.UserRole)
            restore_task(task_id)
            trash_list.takeItem(trash_list.row(selected_item))
            # register undo for restore (undo will soft-delete again)
            self._last_action = {"type": "restore", "task_id": task_id}
            self.show_toast("Selected tasks restored", duration=4000)
        

    def _delete_selected_task(self, trash_list):
        selected_items = trash_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Delete Forever", "Select one or more tasks to delete permanently.")
            return

        answer = QMessageBox.question(
            self,
            "Delete Forever",
            "Are you sure you want to permanently delete the selected task(s)? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        for selected_item in selected_items:
            task_id = selected_item.data(Qt.ItemDataRole.UserRole)
            permanently_delete_task(task_id)
            trash_list.takeItem(trash_list.row(selected_item))
        self.show_toast("Selected tasks permanently deleted")

    def _restore_all_tasks(self, trash_list):
        item_count = trash_list.count()
        if item_count == 0:
            QMessageBox.information(self, "Restore All", "There are no deleted tasks to restore.")
            return
        restored_ids = []
        for index in range(item_count - 1, -1, -1):
            item = trash_list.item(index)
            task_id = item.data(Qt.ItemDataRole.UserRole)
            restore_task(task_id)
            restored_ids.append(task_id)
            trash_list.takeItem(index)
        self._last_action = {"type": "restore_all", "task_ids": restored_ids}
        self.show_toast("All deleted tasks restored", duration=8000, with_undo=True)

    def _delete_all_tasks(self, trash_list):
        item_count = trash_list.count()
        if item_count == 0:
            QMessageBox.information(self, "Delete All", "There are no deleted tasks to delete.")
            return

        answer = QMessageBox.question(
            self,
            "Delete All",
            "Are you sure you want to permanently delete all deleted tasks? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        # capture ids for informational purposes (permanent delete cannot be undone)
        deleted_ids = []
        for index in range(item_count - 1, -1, -1):
            item = trash_list.item(index)
            task_id = item.data(Qt.ItemDataRole.UserRole)
            deleted_ids.append(task_id)
            permanently_delete_task(task_id)
            trash_list.takeItem(index)
        self.show_toast("All deleted tasks permanently deleted")

    def _undo_last_action(self):
        if not self._last_action:
            return
        act = self._last_action
        try:
            if act.get("type") == "soft_delete":
                # undo soft delete by restoring
                restore_task(act.get("task_id"))
            elif act.get("type") == "restore":
                # undo restore by soft-deleting again
                db_delete_task(act.get("task_id"))
            elif act.get("type") == "restore_all":
                # No-op for now; user can manage
                pass
            elif act.get("type") == "move":
                tid = act.get("task_id")
                before = act.get("before", {})
                if tid and before:
                    update_task_position(tid, before.get("position", 0), before.get("column_id", 1))
            elif act.get("type") == "edit":
                before = act.get("before")
                if before:
                    # before is a full task tuple: update fields back
                    try:
                        update_task(
                            before[0], before[1], before[2], before[3], before[4],
                            due_date=before[5], reminder_interval=before[6], priority=before[9],
                            is_recurring=before[10], recurring_type=before[11], tags=before[12]
                        )
                    except Exception:
                        pass
            elif act.get("type") == "add":
                tid = act.get("task_id")
                if tid:
                    try:
                        permanently_delete_task(tid)
                    except Exception:
                        pass
            elif act.get("type") == "restore_all":
                ids = act.get("task_ids", [])
                for tid in ids:
                    try:
                        delete_task(tid)
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            self._last_action = None

    def show_toast(self, message, duration=2000, with_undo=False):
        # Create an in-window toast with optional Undo button
        toast = QFrame(self)
        toast.setStyleSheet(
            "QFrame { background-color: rgba(30,30,30,240); border-radius: 8px; padding: 8px; } QLabel { color: white; } QPushButton { color: #9ad; }"
        )
        layout = QHBoxLayout(toast)
        label = QLabel(message)
        layout.addWidget(label)
        if with_undo:
            undo_btn = QPushButton("Undo")
            undo_btn.clicked.connect(lambda: (self._undo_last_action(), toast.close()))
            layout.addWidget(undo_btn)
        toast.adjustSize()
        toast.setFixedHeight(toast.sizeHint().height())
        toast_width = toast.width()
        x = (self.width() - toast_width) // 2
        y = self.height() - toast.height() - 40
        toast.setGeometry(x, y, toast.sizeHint().width(), toast.sizeHint().height())
        toast.show()
        QTimer.singleShot(duration, toast.close)

    def apply_theme(self):
        self.setStyleSheet(
            "QMainWindow { background-color: #121217; color: #e0e0e0; }"
            "QWidget { background-color: transparent; }"
            "QLabel { color: #e0e0e0; }"
            "QPushButton { font-weight: bold; }"
            "QScrollArea { background-color: transparent; }"
        )

    def closeEvent(self, event):
        self.reminder_engine.stop()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())