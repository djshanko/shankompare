"""Folder comparison result view: filter toolbar + streaming tree + file ops."""

from PySide6.QtCore import (
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    QPoint,
    Qt,
    Signal,
)
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QMenu,
    QPushButton,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from shankompare.compare import NodeResult, Status
from shankompare.vfs.ops import FileOp, OpKind

from .folder_model import (
    _ROOT_INDEX,
    FILTERABLE_STATUSES,
    FolderCompareModel,
    StatusFilterProxy,
)

_FILTER_CHOICES: list[tuple[str, Status]] = [
    ("Unchanged", Status.SAME),
    ("Modified", Status.DIFFERENT),
    ("Left orphans", Status.LEFT_ONLY),
    ("Right orphans", Status.RIGHT_ONLY),
]


def _filter_summary(statuses: frozenset[Status]) -> str:
    if statuses >= FILTERABLE_STATUSES:
        return "Show: All"
    if not statuses:
        return "Show: None"
    if statuses == FILTERABLE_STATUSES - {Status.SAME}:
        return "Show: Differences"
    labels = [label for label, status in _FILTER_CHOICES if status in statuses]
    return "Show: " + " + ".join(labels)


class FolderCompareView(QWidget):
    open_diff_requested = Signal(object, str, str)  # (NodeResult, rel_path, mode)
    ops_requested = Signal(list)  # list[FileOp]
    copy_paths_requested = Signal(list, str)  # (rel_paths, "left" | "right")
    refresh_requested = Signal()  # re-scan, re-checking content only for modified files

    def __init__(self, parent: QWidget | None = None, *, sync_button: QToolButton | None = None):
        super().__init__(parent)
        self._model = FolderCompareModel(self)
        self._proxy = StatusFilterProxy(self)
        self._proxy.setSourceModel(self._model)

        self._filter_btn = QToolButton()
        self._filter_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._filter_btn.setToolTip("Choose which comparison results the tree shows")
        filter_menu = QMenu(self._filter_btn)
        self._filter_actions: dict[Status, QAction] = {}
        for label, status in _FILTER_CHOICES:
            action = filter_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(True)
            action.toggled.connect(self._on_filter_changed)
            self._filter_actions[status] = action
        filter_menu.addSeparator()
        filter_menu.addAction("All", self._filter_select_all)
        filter_menu.addAction("Differences only", self._filter_select_differences)
        self._filter_btn.setMenu(filter_menu)
        # not _on_filter_changed(): the tree it re-expands does not exist yet
        self._filter_btn.setText(_filter_summary(FILTERABLE_STATUSES))

        # Select button: same status options as Show, but each choice selects the
        # matching file rows (for batch copy/delete) instead of filtering the tree.
        self._select_btn = QToolButton()
        self._select_btn.setText("Select")
        self._select_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._select_btn.setToolTip("Select all files matching a comparison status")
        select_menu = QMenu(self._select_btn)
        for label, status in _FILTER_CHOICES:
            select_menu.addAction(label).triggered.connect(
                lambda _=False, s=status: self._select_by_statuses(frozenset({s}))
            )
        select_menu.addSeparator()
        select_menu.addAction("All").triggered.connect(
            lambda _=False: self._select_by_statuses(FILTERABLE_STATUSES)
        )
        select_menu.addAction("Differences only").triggered.connect(
            lambda _=False: self._select_by_statuses(FILTERABLE_STATUSES - {Status.SAME})
        )
        self._select_btn.setMenu(select_menu)

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.setShortcut("F5")
        self._refresh_btn.setToolTip(
            "Re-scan, re-comparing content only for files modified since the last comparison (F5)"
        )
        self._refresh_btn.setEnabled(False)
        self._refresh_btn.clicked.connect(self.refresh_requested)

        tree_btn = QToolButton()
        tree_btn.setText("Tree")
        tree_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tree_menu = QMenu(tree_btn)
        for label, sequence, slot in (
            ("Expand all", "Ctrl+E", self._tree_expand_all),
            ("Collapse all", "Ctrl+Shift+E", self._tree_collapse_all),
        ):
            action = tree_menu.addAction(label)
            action.setShortcut(sequence)
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            self.addAction(action)
            action.triggered.connect(slot)
        tree_btn.setMenu(tree_menu)

        prev_btn = QPushButton("◀ Prev diff")
        next_btn = QPushButton("Next diff ▶")
        prev_btn.setShortcut("F7")
        next_btn.setShortcut("F8")
        prev_btn.setToolTip("Select the previous differing file (F7)")
        next_btn.setToolTip("Select the next differing file (F8)")
        prev_btn.clicked.connect(lambda: self._goto_diff(-1))
        next_btn.clicked.connect(lambda: self._goto_diff(+1))

        self._tree = QTreeView()
        self._tree.setModel(self._proxy)
        self._tree.setUniformRowHeights(True)
        self._tree.setAlternatingRowColors(True)
        self._tree.setColumnWidth(0, 320)
        self._tree.setColumnWidth(2, 150)
        self._tree.setColumnWidth(4, 150)
        # activated fires on both double-click and Enter, so it also gives us
        # "open the selected pair" from the keyboard for free.
        self._tree.activated.connect(self._on_activated)
        self._tree.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._show_context_menu)

        # File-op shortcuts, scoped to this view so they don't fire from other tabs.
        for sequence, slot in (
            ("Alt+Right", lambda: self._copy_selected("right")),
            ("Alt+Left", lambda: self._copy_selected("left")),
            ("Ctrl+Del", lambda: self._delete_selected("left")),
            ("Ctrl+Shift+Del", lambda: self._delete_selected("right")),
            ("F2", self._rename_selected),
        ):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self._refresh_btn)
        toolbar.addWidget(self._filter_btn)
        toolbar.addWidget(self._select_btn)
        toolbar.addWidget(tree_btn)
        if sync_button is not None:
            toolbar.addSpacing(8)
            toolbar.addWidget(sync_button)

        toolbar.addStretch(1)
        toolbar.addWidget(prev_btn)
        toolbar.addWidget(next_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(toolbar)
        layout.addWidget(self._tree, 1)

    # --- streaming slots (connected to CompareWorker signals) -----------------

    def compare_started(self) -> None:
        self._model.clear()

    def on_dir_scanned(self, node: NodeResult) -> None:
        self._model.on_dir_scanned(node)

    def on_content_checked(self, node: NodeResult) -> None:
        self._model.on_content_checked(node)

    def set_result(self, root: NodeResult) -> None:
        self._model.set_result(root)
        self.expand_differences()
        self._refresh_btn.setEnabled(True)

    # --- interaction -----------------------------------------------------------

    def _tree_expand_all(self) -> None:
        self._tree.expandAll()

    def _tree_collapse_all(self) -> None:
        self._tree.collapseAll()

    def _on_filter_changed(self, _checked: bool = False) -> None:
        selected = frozenset(
            status for status, action in self._filter_actions.items() if action.isChecked()
        )
        self._proxy.set_statuses(selected)
        self._filter_btn.setText(_filter_summary(selected))
        self.expand_differences()

    def _set_filter_statuses(self, statuses: frozenset[Status]) -> None:
        """Applies a preset in one pass, so the proxy re-filters once, not four times."""
        for status, action in self._filter_actions.items():
            action.blockSignals(True)
            action.setChecked(status in statuses)
            action.blockSignals(False)
        self._on_filter_changed()

    def _filter_select_all(self) -> None:
        self._set_filter_statuses(FILTERABLE_STATUSES)

    def _filter_select_differences(self) -> None:
        self._set_filter_statuses(FILTERABLE_STATUSES - {Status.SAME})

    # --- select by status --------------------------------------------------------

    def _select_by_statuses(self, statuses: frozenset[Status]) -> None:
        """Select every visible file row whose status is in ``statuses``.

        Directories are skipped so batch file operations stay predictable (a
        differing folder would otherwise be selected alongside its children)."""
        rows: list[QModelIndex] = []
        self._flat_visible(QModelIndex(), rows)
        matches = [index for index in rows if self._row_has_status(index, statuses)]
        selection_model = self._tree.selectionModel()
        if not matches:
            selection_model.clearSelection()
            return
        selection = QItemSelection()
        for index in matches:
            selection.select(index, index)
        selection_model.select(
            selection,
            QItemSelectionModel.SelectionFlag.ClearAndSelect
            | QItemSelectionModel.SelectionFlag.Rows,
        )
        first = matches[0]
        self._reveal_ancestors(first)
        # NoUpdate: move the current index for scrolling without letting the view's
        # default selection command collapse the multi-row selection to just this row.
        selection_model.setCurrentIndex(first, QItemSelectionModel.SelectionFlag.NoUpdate)
        self._tree.scrollTo(first, QTreeView.ScrollHint.PositionAtCenter)

    def _row_has_status(self, index: QModelIndex, statuses: frozenset[Status]) -> bool:
        item = self._proxy.data(index, FolderCompareModel.NodeRole)
        return item is not None and not item.node.is_dir and item.node.status in statuses

    def _reveal_ancestors(self, index: QModelIndex) -> None:
        parent = index.parent()
        while parent.isValid():
            self._tree.expand(parent)
            parent = parent.parent()

    def expand_differences(self, parent: QModelIndex = _ROOT_INDEX) -> None:
        for row in range(self._proxy.rowCount(parent)):
            index = self._proxy.index(row, 0, parent)
            item = self._proxy.data(index, FolderCompareModel.NodeRole)
            if item is not None and item.node.is_dir and item.node.status is not Status.SAME:
                self._tree.expand(index)
                self.expand_differences(index)

    def _on_activated(self, proxy_index: QModelIndex) -> None:
        item = self._proxy.data(proxy_index, FolderCompareModel.NodeRole)
        if item is None:
            return
        node = item.node
        # A file present on only one side opens too: the missing side shows as
        # an empty pane, so the content is still viewable (and saveable).
        if not node.is_dir:
            self.open_diff_requested.emit(node, str(item.rel_path), "auto")

    # --- file operations context menu ---------------------------------------------

    def _selected_items(self) -> list:
        items = []
        for index in self._tree.selectionModel().selectedRows(0):
            item = self._proxy.data(index, FolderCompareModel.NodeRole)
            if item is not None:
                items.append(item)
        return items

    def _show_context_menu(self, pos: QPoint) -> None:
        items = self._selected_items()
        if not items:
            return
        with_left = [i for i in items if i.node.left is not None]
        with_right = [i for i in items if i.node.right is not None]
        file_pairs = [
            i
            for i in items
            if not i.node.is_dir and i.node.left is not None and i.node.right is not None
        ]

        menu = QMenu(self)

        if len(items) == 1 and not items[0].node.is_dir:
            target = items[0]
            one_sided = target.node.left is None or target.node.right is None
            verb = "Open" if one_sided else "Compare"
            for kind, mode in (("text", "text"), ("hex", "hex")):
                action = menu.addAction(f"{verb} as {kind}")
                action.triggered.connect(
                    lambda _=False, i=target, m=mode: self.open_diff_requested.emit(
                        i.node, str(i.rel_path), m
                    )
                )
            menu.addSeparator()

        def add(label: str, eligible: list, builder) -> None:
            action = menu.addAction(label)
            if eligible:
                ops = [builder(item) for item in eligible]
                action.triggered.connect(lambda _=False, o=ops: self.ops_requested.emit(o))
            else:
                action.setEnabled(False)

        add("Copy to right", with_left, lambda i: FileOp(OpKind.COPY_LTR, str(i.rel_path)))
        add("Copy to left", with_right, lambda i: FileOp(OpKind.COPY_RTL, str(i.rel_path)))
        menu.addSeparator()
        add("Delete on left", with_left, lambda i: FileOp(OpKind.DELETE_LEFT, str(i.rel_path)))
        add("Delete on right", with_right, lambda i: FileOp(OpKind.DELETE_RIGHT, str(i.rel_path)))
        menu.addSeparator()
        add(
            "Copy timestamp to right",
            file_pairs,
            lambda i: FileOp(OpKind.MTIME_LTR, str(i.rel_path)),
        )
        add(
            "Copy timestamp to left",
            file_pairs,
            lambda i: FileOp(OpKind.MTIME_RTL, str(i.rel_path)),
        )
        menu.addSeparator()
        rename_action = menu.addAction("Rename…")
        rename_action.setEnabled(len(items) == 1)
        if len(items) == 1:
            rename_action.triggered.connect(lambda _=False, i=items[0]: self._rename(i))
        menu.addSeparator()

        for label, eligible, side in (
            ("Copy left path", with_left, "left"),
            ("Copy right path", with_right, "right"),
        ):
            action = menu.addAction(label)
            if eligible:
                rel_paths = [str(i.rel_path) for i in eligible]
                action.triggered.connect(
                    lambda _=False, p=rel_paths, s=side: self.copy_paths_requested.emit(p, s)
                )
            else:
                action.setEnabled(False)

        menu.exec(self._tree.viewport().mapToGlobal(pos))

    # --- keyboard-driven file operations -----------------------------------------

    def _copy_selected(self, to_side: str) -> None:
        """Copy the selected entries toward ``to_side`` ("left" or "right").

        Only entries that actually exist on the *source* side are eligible; the
        rest are silently skipped (mirrors the context-menu enable rules)."""
        if to_side == "right":
            kind, source = OpKind.COPY_LTR, "left"
        else:
            kind, source = OpKind.COPY_RTL, "right"
        eligible = [i for i in self._selected_items() if getattr(i.node, source) is not None]
        if eligible:
            self.ops_requested.emit([FileOp(kind, str(i.rel_path)) for i in eligible])

    def _delete_selected(self, side: str) -> None:
        kind = OpKind.DELETE_LEFT if side == "left" else OpKind.DELETE_RIGHT
        eligible = [i for i in self._selected_items() if getattr(i.node, side) is not None]
        if eligible:
            self.ops_requested.emit([FileOp(kind, str(i.rel_path)) for i in eligible])

    def _rename_selected(self) -> None:
        items = self._selected_items()
        if len(items) == 1:
            self._rename(items[0])

    def _rename(self, item) -> None:
        new_name, ok = QInputDialog.getText(
            self, "Rename", f"New name for {item.node.name}:", text=item.node.name
        )
        new_name = new_name.strip()
        if ok and new_name and new_name != item.node.name:
            self.ops_requested.emit([FileOp(OpKind.RENAME, str(item.rel_path), new_name=new_name)])

    # --- next/previous difference ------------------------------------------------

    def _flat_visible(self, parent: QModelIndex, out: list[QModelIndex]) -> None:
        for row in range(self._proxy.rowCount(parent)):
            index = self._proxy.index(row, 0, parent)
            out.append(index)
            self._flat_visible(index, out)  # navigate into collapsed dirs too

    def _is_diff_row(self, index: QModelIndex) -> bool:
        item = self._proxy.data(index, FolderCompareModel.NodeRole)
        return item is not None and not item.node.is_dir and item.node.status is not Status.SAME

    def _goto_diff(self, step: int) -> None:
        rows: list[QModelIndex] = []
        self._flat_visible(QModelIndex(), rows)
        diff_positions = [i for i, index in enumerate(rows) if self._is_diff_row(index)]
        if not diff_positions:
            return
        current = self._tree.currentIndex().siblingAtColumn(0)
        position = rows.index(current) if current.isValid() and current in rows else -1
        if step > 0:
            candidates = [i for i in diff_positions if i > position]
            target = candidates[0] if candidates else diff_positions[0]
        else:
            candidates = [i for i in diff_positions if 0 <= i < position]
            target = candidates[-1] if candidates else diff_positions[-1]
        index = rows[target]
        self._tree.setCurrentIndex(index)
        self._tree.scrollTo(index, QTreeView.ScrollHint.PositionAtCenter)
