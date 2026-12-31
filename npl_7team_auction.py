"""Standalone launcher for the Custom 7-Team NPL 2026 Live Player Auction System.

- Uses native PySide6 desktop GUI (7 separate QTableWidget squad tables) if PySide6 is installed.
- Automatically falls back to the full Flask web UI at http://127.0.0.1:<port>/npl7-auction
  sharing the exact same SQLite database (`real_cricket_2026.db`).

Usage:
    python npl_7team_auction.py
    python npl_7team_auction.py --web
"""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser

from cricket_app.config import DEFAULT_HOST, DEFAULT_PORT
from cricket_app.npl7_auction import Npl7AuctionEngine
from cricket_app.server import create_app


def _launch_pyside6_desktop(engine: Npl7AuctionEngine) -> None:
    from PySide6.QtWidgets import (  # type: ignore[import-not-found]
        QApplication,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    class AuctionWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("NPL 2026 — 7-Team Live Player Auction (6 Retained • 15×7=105 Sold)")
            self.resize(1380, 820)
            self.setStyleSheet(
                "QMainWindow, QWidget { background: #071229; color: #f1f5f9; }"
                "QGroupBox { border: 1px solid #facc15; border-radius: 6px; margin-top: 8px; padding-top: 10px; font-weight: bold; }"
                "QTableWidget { background: #fffdf7; color: #0f172a; gridline-color: #cbd5e1; font-size: 11px; }"
                "QPushButton { background: #facc15; color: #0f172a; font-weight: bold; padding: 6px 12px; border-radius: 5px; }"
            )
            root = QWidget()
            self.setCentralWidget(root)
            layout = QVBoxLayout(root)

            top = QHBoxLayout()
            self.summary_lbl = QLabel()
            top.addWidget(self.summary_lbl, 1)

            btn_auto_ret = QPushButton("Demo Fill 6 Retained/Team (42)")
            btn_auto_ret.clicked.connect(self._auto_retain)
            top.addWidget(btn_auto_ret)

            btn_auto_sold = QPushButton("Demo Fill 15 Sold/Team (105)")
            btn_auto_sold.clicked.connect(self._auto_sold)
            top.addWidget(btn_auto_sold)

            btn_reset = QPushButton("Reset Auction")
            btn_reset.clicked.connect(self._reset)
            top.addWidget(btn_reset)
            layout.addLayout(top)

            self.grid = QGridLayout()
            self.team_tables: dict[int, tuple[QGroupBox, QTableWidget]] = {}
            layout.addLayout(self.grid, 1)
            self.refresh()

        def _auto_retain(self) -> None:
            engine.auto_fill_demo_retentions()
            self.refresh()

        def _auto_sold(self) -> None:
            engine.auto_fill_remaining_sold_slots()
            self.refresh()

        def _reset(self) -> None:
            ans = QMessageBox.question(self, "Confirm Reset", "Reset all 7 team squads and bids?")
            if ans == QMessageBox.StandardButton.Yes:
                engine.reset_full_auction()
                self.refresh()

        def refresh(self) -> None:
            dash = engine.get_dashboard()
            cap = dash["capacity"]
            self.summary_lbl.setText(
                f"NPL 2026 Custom 7-Team Auction | Retained: {cap['retained_filled']}/{cap['total_retained_slots']} (6×7=42) "
                f"| Sold: {cap['sold_filled']}/{cap['total_sold_slots']} (15×7=105) | Total: {cap['total_filled']}/{cap['total_squad_slots']}"
            )
            for idx, team in enumerate(dash["teams"]):
                if team["id"] not in self.team_tables:
                    box = QGroupBox(team["name"])
                    bl = QVBoxLayout(box)
                    tbl = QTableWidget(0, 6)
                    tbl.setHorizontalHeaderLabels(["No.", "Player Name", "Country", "Role", "Status", "Price"])
                    bl.addWidget(tbl)
                    self.grid.addWidget(box, idx // 4, idx % 4)
                    self.team_tables[team["id"]] = (box, tbl)
                box, tbl = self.team_tables[team["id"]]
                box.setTitle(
                    f"{team['name']} | Ret {team['retained_count']}/6 | Sold {team['sold_count']}/15 | Rem {team['remaining_purse']}L"
                )
                rows = team["all_players"]
                tbl.setRowCount(len(rows))
                for r_i, p in enumerate(rows):
                    for c_i, val in enumerate([p["player_no"], p["name"], p["country"], p["role"], p["status"], f"{p['price']}L"]):
                        tbl.setItem(r_i, c_i, QTableWidgetItem(str(val)))

    app = QApplication(sys.argv)
    win = AuctionWindow()
    win.show()
    sys.exit(app.exec())


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="NPL 2026 — 7-Team Live Player Auction Manager")
    parser.add_argument("--web", action="store_true", help="Force browser web UI mode.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--host", default=DEFAULT_HOST)
    args = parser.parse_args(argv)

    engine = Npl7AuctionEngine()
    if not args.web:
        try:
            import PySide6  # noqa: F401
        except ImportError:
            print("[INFO] PySide6 is not installed (install with `pip install PySide6` for native desktop mode).")
            print("[INFO] Launching the full interactive 7-Team Auction Room in your browser instead...")
        else:
            _launch_pyside6_desktop(engine)
            return

    app = create_app()
    url = f"http://{args.host}:{args.port}/npl7-auction"
    threading.Timer(0.8, lambda: webbrowser.open(url, new=2)).start()
    print(f"NPL 2026 7-Team Auction Room running at: {url}")
    app.run(host=args.host, port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
