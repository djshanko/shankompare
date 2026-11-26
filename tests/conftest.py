"""Fixtures shared by the headless UI tests."""

from collections.abc import Iterator
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def app() -> Iterator["QApplication"]:
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication

    application = QApplication.instance() or QApplication([])
    yield application

    # Signal connections can keep entire widget trees alive after a test returns.
    # Destroy their roots while Qt can still deliver deferred deletion events.
    for widget in application.topLevelWidgets():
        if widget.parent() is None:
            widget.deleteLater()
    application.sendPostedEvents(None, QEvent.Type.DeferredDelete)
