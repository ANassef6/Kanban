from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QTextEdit, QComboBox, QSpinBox, 
                             QPushButton, QFormLayout, QMessageBox, QFrame, 
                             QDateTimeEdit, QCheckBox)
from PyQt6.QtCore import Qt, QDateTime
from core.database import add_task, update_task, get_columns

class TaskDialog(QDialog):
    def __init__(self, parent=None, task=None):
        super().__init__(parent)
        self.task = task
        self.setWindowTitle("Edit Task" if task else "Add New Task")
        self.setMinimumWidth(400)
        self.setup_ui()
        if task:
            self.populate_task(task)

    def setup_ui(self):
        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # Title
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Enter task title...")
        form_layout.addRow("Title:", self.title_input)

        # Description
        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("Enter task description...")
        self.desc_input.setMaximumHeight(100)
        form_layout.addRow("Description:", self.desc_input)

        # Column
        self.column_input = QComboBox()
        for column_id, column_name in get_columns():
            self.column_input.addItem(column_name, column_id)
        form_layout.addRow("Column:", self.column_input)

        # Priority
        self.priority_input = QComboBox()
        self.priority_input.addItems(["Low", "Medium", "High", "Urgent"])
        form_layout.addRow("Priority:", self.priority_input)

        # Tags
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("comma, separated, tags")
        form_layout.addRow("Tags:", self.tags_input)

        # Due Date
        due_layout = QHBoxLayout()
        self.due_checkbox = QCheckBox("Set due date")
        self.due_checkbox.stateChanged.connect(self.on_due_toggled)
        self.due_date_input = QDateTimeEdit(QDateTime.currentDateTime())
        self.due_date_input.setCalendarPopup(True)
        self.due_date_input.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.due_date_input.setEnabled(False)
        due_layout.addWidget(self.due_checkbox)
        due_layout.addWidget(self.due_date_input)
        form_layout.addRow("Due Date:", due_layout)

        # Reminder Interval
        self.interval_input = QSpinBox()
        self.interval_input.setRange(0, 1440)
        form_layout.addRow("Reminder:", self.interval_input)

        # Recurrence
        self.recurrence_input = QComboBox()
        self.recurrence_input.addItems(["None", "Daily", "Weekly", "Monthly"])
        form_layout.addRow("Recurrence:", self.recurrence_input)

        layout.addLayout(form_layout)

        # Buttons
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Save Task")
        self.save_btn.clicked.connect(self.save_task)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    def populate_task(self, task):
        self.title_input.setText(task[1])
        self.desc_input.setPlainText(task[2] or "")
        self.column_input.setCurrentIndex(self.column_input.findData(task[3]))
        self.priority_input.setCurrentText(task[9])
        self.tags_input.setText(task[12] or "")
        interval_minutes = 0
        if task[6]:
            interval_minutes = max(1, (task[6] // 60) if task[6] >= 60 else 1)
        self.interval_input.setValue(interval_minutes)

        if task[5]:
            try:
                due = QDateTime.fromString(task[5], "yyyy-MM-dd HH:mm:ss")
                if not due.isValid():
                    due = QDateTime.fromString(task[5], "yyyy-MM-dd HH:mm")
                if due.isValid():
                    self.due_checkbox.setChecked(True)
                    self.due_date_input.setDateTime(due)
            except Exception:
                pass

    def on_due_toggled(self, checked):
        self.due_date_input.setEnabled(bool(checked))

    def save_task(self):
        title = self.title_input.text().strip()
        if not title:
            QMessageBox.warning(self, "Error", "Title is required!")
            return

        description = self.desc_input.toPlainText().strip()
        priority = self.priority_input.currentText()
        tags = self.tags_input.text().strip()
        interval_minutes = self.interval_input.value()
        recurrence = self.recurrence_input.currentText()

        rec_type = None
        if recurrence != "None":
            rec_type = recurrence

        try:
            due_date = None
            if self.due_checkbox.isChecked():
                due_date = self.due_date_input.dateTime().toString("yyyy-MM-dd HH:mm:ss")

            column_id = self.column_input.currentData()
            if self.task:
                # register undo: capture previous state from self.task
                parent = self.parent()
                before = self.task
                update_task(
                    self.task[0],
                    title,
                    description,
                    column_id,
                    self.task[4],
                    due_date=due_date,
                    reminder_interval=interval_minutes,
                    priority=priority,
                    is_recurring=(recurrence != "None"),
                    recurring_type=rec_type,
                    tags=tags
                )
                # after state
                try:
                    after = get_task_by_id(self.task[0])
                    if parent and hasattr(parent, '_last_action'):
                        parent._last_action = {"type": "edit", "before": before, "after": after}
                except Exception:
                    pass
                QMessageBox.information(self, "Success", "Task updated successfully!")
            else:
                new_id = add_task(
                    title=title,
                    description=description,
                    column_id=column_id,
                    position=0,
                    due_date=due_date,
                    reminder_interval=interval_minutes,
                    priority=priority,
                    is_recurring=(recurrence != "None"),
                    recurring_type=rec_type,
                    tags=tags
                )
                # register undo for add
                try:
                    parent = self.parent()
                    if parent and hasattr(parent, '_last_action'):
                        parent._last_action = {"type": "add", "task_id": new_id}
                except Exception:
                    pass
                QMessageBox.information(self, "Success", "Task added successfully!")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save task: {e}")
