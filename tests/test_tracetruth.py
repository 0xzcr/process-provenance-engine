"""
TraceTruth's claims, tested: replay rebuilds exactly what was written, pastes are found,
pauses are measured, passwords are stored salted. The editor runs on Qt's offscreen platform.
"""

import hashlib
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import db.connection
from auth.password import hash_password, verify_password
from auth.service import authenticate, ensure_default_users
from db.schema import create_schema
from editor.trace_editor import TraceEditor, diff_span
from reviewer.paste_detector import detect_pastes
from reviewer.replay import apply_event
from reviewer.timeline import analyze_timeline


class RecordingLogger:
    """Stores events in the same row shape list_events() returns."""

    def __init__(self):
        self.events = []

    def log(self, event_type, content=None, cursor_pos=None, selection_start=None, selection_end=None):
        self.events.append((time.time(), event_type, content, cursor_pos, selection_start, selection_end))


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def replay(events):
    text = ""
    for event in events:
        text = apply_event(text, event)
    return text


def select(editor, start, end):
    cursor = editor.textCursor()
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.KeepAnchor)
    editor.setTextCursor(cursor)


def test_replay_rebuilds_the_final_text_after_every_kind_of_edit(app):
    logger = RecordingLogger()
    editor = TraceEditor(logger)

    QTest.keyClicks(editor, "hello world")
    select(editor, 6, 11)
    QTest.keyClicks(editor, "there")                 # typing over a selection replaces it
    QTest.keyClick(editor, Qt.Key_Return)
    QTest.keyClicks(editor, "line two")
    QTest.keyClick(editor, Qt.Key_Backspace)
    QTest.keyClick(editor, Qt.Key_Backspace)
    QApplication.clipboard().setText("PASTED TEXT")
    editor.paste()
    editor.undo()                                     # undo changes the text without a key event
    select(editor, 0, 5)
    editor.cut()

    assert editor.toPlainText() == " there\nline t"
    assert replay(logger.events) == editor.toPlainText()
    kinds = {event[1] for event in logger.events}
    assert {"KEYPRESS", "BACKSPACE", "PASTE", "EDIT"} <= kinds


def test_pastes_are_detected_with_their_content(app):
    logger = RecordingLogger()
    editor = TraceEditor(logger)
    QTest.keyClicks(editor, "my essay: ")
    QApplication.clipboard().setText("a paragraph copied from somewhere else entirely")
    editor.paste()
    pastes = detect_pastes(logger.events)
    assert [paste["content"] for paste in pastes] == ["a paragraph copied from somewhere else entirely"]


def test_formatting_changes_are_not_logged_as_edits(app):
    logger = RecordingLogger()
    editor = TraceEditor(logger)
    QTest.keyClicks(editor, "bold me")
    count = len(logger.events)
    select(editor, 0, 4)
    editor.setFontWeight(700)
    assert len(logger.events) == count


def test_older_key_press_events_still_replay():
    events = [
        (1, "KEYPRESS", "a", 0, 0, 0),
        (2, "KEYPRESS", "b", 1, 1, 1),
        (3, "BACKSPACE", None, 2, 2, 2),
        (4, "SAVE", None, None, None, None),
    ]
    assert replay(events) == "a"


def test_diff_span():
    assert diff_span("hello world", "hello there") == (6, 11, "there")
    assert diff_span("", "abc") == (0, 0, "abc")
    assert diff_span("abc", "") == (0, 3, "")
    assert diff_span("aaa", "aaaa") == (3, 3, "a")


def test_timeline_reports_pauses():
    events = [(0, "KEYPRESS", "a", 0, 0, 0), (10, "KEYPRESS", "b", 1, 1, 1), (100, "KEYPRESS", "c", 2, 2, 2)]
    lines = analyze_timeline(events, pause_threshold_sec=60)
    assert "Total duration: 100 seconds" in lines
    assert any(line.endswith("(90s)") for line in lines)


def test_passwords_are_salted_and_old_hashes_still_verify():
    first = hash_password("student123")
    second = hash_password("student123")
    assert first != second and first.startswith("scrypt$")
    assert verify_password("student123", first)
    assert not verify_password("wrong", first)
    legacy = "sha256$" + hashlib.sha256(b"student123").hexdigest()   # what older versions stored
    assert verify_password("student123", legacy)
    assert not verify_password("wrong", legacy)


def test_default_accounts_log_in(tmp_path, monkeypatch):
    monkeypatch.setattr(db.connection, "DB_DIR", str(tmp_path))
    monkeypatch.setattr(db.connection, "DB_PATH", str(tmp_path / "events.db"))
    create_schema()
    ensure_default_users()
    assert authenticate("student", "student123")["role"] == "student"
    assert authenticate("reviewer", "reviewer123")["role"] == "reviewer"
    assert authenticate("student", "wrong") is None


def test_windows_build_and_the_reviewer_loads_a_session(app, tmp_path, monkeypatch):
    from ui.login_window import LoginWindow
    from ui.reviewer_window import ReviewerWindow
    from ui.student_window import StudentWindow

    monkeypatch.setattr(db.connection, "DB_DIR", str(tmp_path))
    monkeypatch.setattr(db.connection, "DB_PATH", str(tmp_path / "events.db"))
    create_schema()
    ensure_default_users()
    LoginWindow()
    student = StudentWindow(authenticate("student", "student123"))
    QTest.keyClicks(student.editor, "an honest essay")
    student.save_document()
    reviewer = ReviewerWindow()
    reviewer.load_session(student.session_manager.session_id)
    assert reviewer.doc_viewer.toPlainText() == "an honest essay"
