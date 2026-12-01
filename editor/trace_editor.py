from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTextEdit

# keys whose change is labelled as typing even though their text is not printable
TYPING_KEYS = {Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab}


def diff_span(old, new):
    """
    The single edit that turns old into new: (start, old_end, inserted), meaning
    new == old[:start] + inserted + old[old_end:].
    """
    start = 0
    limit = min(len(old), len(new))
    while start < limit and old[start] == new[start]:
        start += 1
    old_end = len(old)
    new_end = len(new)
    while old_end > start and new_end > start and old[old_end - 1] == new[new_end - 1]:
        old_end -= 1
        new_end -= 1
    return start, old_end, new[start:new_end]


class TraceEditor(QTextEdit):
    """
    Logs every change to the text, not every keystroke. Typing over a selection, Enter,
    cut, undo, drag-and-drop and input methods all change the text in ways key events
    do not describe, so each change is measured by diffing the text before and after.
    The key and paste handlers only label the change that follows them.
    """

    def __init__(self, event_logger):
        super().__init__()
        self.event_logger = event_logger
        self.pending_kind = None
        self.last_text = ""
        self.textChanged.connect(self.record_change)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_Backspace:
            self.pending_kind = "BACKSPACE"
        elif key == Qt.Key_Delete:
            self.pending_kind = "DELETE"
        elif key in TYPING_KEYS or event.text().isprintable() and event.text():
            self.pending_kind = "KEYPRESS"
        # shortcuts (cut, undo, ...) stay unlabelled and are logged as EDIT; Ctrl+V reaches insertFromMimeData
        super().keyPressEvent(event)
        self.pending_kind = None

    def insertFromMimeData(self, source):
        self.pending_kind = "PASTE"
        super().insertFromMimeData(source)
        self.pending_kind = None

    def record_change(self):
        new_text = self.toPlainText()
        if new_text == self.last_text:
            return  # formatting only
        start, old_end, inserted = diff_span(self.last_text, new_text)
        self.last_text = new_text
        self.event_logger.log(
            self.pending_kind or "EDIT",
            content=inserted,
            cursor_pos=start,
            selection_start=start,
            selection_end=old_end,
        )
