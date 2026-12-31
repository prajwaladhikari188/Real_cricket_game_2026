"""Flask routes for the 7-Team NPL 2026 Live Paper-and-Board Auction System."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, Response, jsonify, render_template, request

from .engine import Npl7AuctionEngine
from .exports import build_csv_bytes, build_pdf_bytes, build_xlsx_bytes


def create_npl7_blueprint(db_path: Path | str | None = None) -> Blueprint:
    bp = Blueprint("npl7_auction", __name__)
    engine = Npl7AuctionEngine(db_path=db_path)

    @bp.get("/npl7-auction")
    def npl7_page():
        return render_template("npl7_auction.html")

    @bp.get("/api/npl7/dashboard")
    def dashboard():
        return jsonify(engine.get_dashboard())

    @bp.post("/api/npl7/settings")
    def settings():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.update_settings(
                starting_purse=p.get("starting_purse"),
                max_overseas=p.get("max_overseas"),
                min_nepalese=p.get("min_nepalese"),
                timer_seconds=p.get("timer_seconds"),
            ))
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/retain")
    def retain():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.retain_player(int(p["team_id"]), int(p["player_id"]), int(p["price"])))
        except (KeyError, ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/unretain")
    def unretain():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.unretain_player(int(p["player_id"])))
        except (KeyError, ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/auto-retain")
    def auto_retain():
        try:
            return jsonify(engine.auto_fill_demo_retentions())
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.get("/api/npl7/s3-retentions")
    def s3_retentions():
        return jsonify(engine.get_s3_retentions())

    @bp.get("/api/npl7/npl8-retentions")
    def npl8_retentions():
        return jsonify(engine.get_s3_retentions()["npl8_setup"])

    @bp.post("/api/npl7/load-s3-retentions")
    def load_s3_retentions():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.load_s3_retentions(int(p.get("default_price", 25))))
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/start-live")
    def start_live():
        return jsonify(engine.start_live_auction())

    @bp.post("/api/npl7/serial-mode")
    def serial_mode():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(
                engine.set_serial_mode(
                    enabled=bool(p.get("enabled", True)),
                    max_bid_cap=int(p.get("max_bid_cap", 204)),
                )
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/next-player")
    def next_player():
        try:
            return jsonify(engine.next_serial_player())
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/select-player")
    def select_player():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.select_player(int(p["player_id"])))
        except (KeyError, ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/bid")
    def bid():
        p = request.get_json(silent=True) or {}
        try:
            raw_amt = p.get("amount")
            return jsonify(engine.place_bid(int(p["team_id"]), int(raw_amt) if raw_amt is not None else None))
        except (KeyError, ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/undo-bid")
    def undo_bid():
        try:
            return jsonify(engine.undo_last_bid())
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/sold")
    def sold():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.mark_sold(
                team_id=int(p["team_id"]) if p.get("team_id") else None,
                price=int(p["price"]) if p.get("price") is not None else None,
            ))
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/unsold")
    def unsold():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.mark_unsold_or_withdrawn(str(p.get("status", "UNSOLD")), str(p.get("note", ""))))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/reset-player")
    def reset_player():
        p = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.reset_player_auction(int(p["player_id"])))
        except (KeyError, ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/auto-fill-sold")
    def auto_fill_sold():
        try:
            return jsonify(engine.auto_fill_remaining_sold_slots())
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/api/npl7/close")
    def close_auction():
        return jsonify(engine.close_auction())

    @bp.post("/api/npl7/reset-all")
    def reset_all():
        return jsonify(engine.reset_full_auction())

    @bp.get("/api/npl7/export/csv")
    def export_csv():
        data = build_csv_bytes(engine.get_dashboard())
        return Response(
            data,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=npl_2026_7team_auction.csv"},
        )

    @bp.get("/api/npl7/export/excel")
    def export_excel():
        data = build_xlsx_bytes(engine.get_dashboard())
        return Response(
            data,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=npl_2026_7team_auction.xlsx"},
        )

    @bp.get("/api/npl7/export/pdf")
    def export_pdf():
        data = build_pdf_bytes(engine.get_dashboard())
        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment; filename=npl_2026_7team_auction_a4.pdf"},
        )

    return bp
