from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel, QPushButton, QHBoxLayout
from PyQt6.QtCore import Qt, QMimeData
from PyQt6.QtGui import QPixmap, QDrag

class TaskCard(QFrame):
    def __init__(self, task_id, title, description, priority, tags, due_date=None, delete_callback=None, edit_callback=None):
        super().__init__()
        self.task_id = task_id
        self.delete_callback = delete_callback
        self.edit_callback = edit_callback
        self.setStyleSheet(
            "QFrame { background-color: #23232b; border: 1px solid #3c3c49; border-radius: 12px; padding: 12px; }"
            "QLabel { color: #e5e5e5; }"
            "QPushButton { background-color: #7f1d1d; color: white; border: none; padding: 4px 8px; border-radius: 6px; }"
            "QPushButton:hover { background-color: #a11a1a; }"
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        title_row = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        title_row.addWidget(title_label)
        title_row.addStretch()
        if self.edit_callback:
            edit_button = QPushButton("Edit")
            edit_button.setFixedHeight(28)
            edit_button.clicked.connect(self.on_edit_clicked)
            title_row.addWidget(edit_button)
        if self.delete_callback:
            delete_button = QPushButton("Delete")
            delete_button.setFixedHeight(28)
            delete_button.clicked.connect(self.on_delete_clicked)
            title_row.addWidget(delete_button)
        layout.addLayout(title_row)

        desc_label = QLabel(description if description else "")
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet("font-size: 12px; color: #b8bbc2;")
        layout.addWidget(desc_label)

        info_label = QLabel(f"Priority: {priority} | Tags: {tags}")
        info_label.setStyleSheet("font-size: 10px; color: #9da2b3;")
        layout.addWidget(info_label)

        if due_date:
            due_text = due_date[:16] if isinstance(due_date, str) else str(due_date)
            due_label = QLabel(f"Due: {due_text}")
            due_label.setStyleSheet("font-size: 10px; color: #f4b400;")
            layout.addWidget(due_label)

    def on_delete_clicked(self):
        if callable(self.delete_callback):
            self.delete_callback(self.task_id)

    def on_edit_clicked(self):
        if callable(self.edit_callback):
            self.edit_callback(self.task_id)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            if (event.position().toPoint() - self.drag_pos).manhattanLength() > 5:
                drag = QDrag(self)
                mime_data = QMimeData()
                mime_data.setText(str(self.task_id))
                drag.setMimeData(mime_data)

                # Create a pixmap for the drag icon
                pixmap = QPixmap(self.size())
                pixmap.fill(Qt.GlobalColor.white)
                drag.setPixmap(pixmap)
                drag.exec(Qt.DropAction.MoveAction)
