"""Flask Blueprint exposing the v2 Cricket Player Auction REST API & SSE stream."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from flask import Blueprint, Response, jsonify, request, stream_with_context

from .engine import AuctionEngine


def create_auction_blueprint(db_path: Path | str | None = None) -> Blueprint:
    bp = Blueprint("auction_v2", __name__, url_prefix="/api/auction/v2")
    engine = AuctionEngine(db_path=db_path)

    @bp.get("/meta")
    def meta():
        return jsonify(engine.get_meta())

    @bp.get("/players")
    def list_players():
        players = engine.list_players(
            league_id=request.args.get("league_id", "npl"),
            category=request.args.get("category", ""),
            role=request.args.get("role", ""),
            country=request.args.get("country", ""),
            overseas=request.args.get("overseas", ""),
            q=request.args.get("q", ""),
        )
        return jsonify({"players": players, "count": len(players)})

    @bp.post("/players")
    def upsert_player():
        payload = request.get_json(silent=True) or {}
        try:
            player = engine.upsert_player(payload)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"player": player}), 201

    @bp.get("/sessions")
    def list_sessions():
        limit = request.args.get("limit", default=20, type=int) or 20
        return jsonify({"sessions": engine.list_sessions(limit)})

    @bp.post("/sessions")
    def create_session():
        payload = request.get_json(silent=True) or {}
        try:
            state = engine.create_session(
                league_id=str(payload.get("league_id", "npl")),
                mode=str(payload.get("mode", "npl")),
                name=str(payload.get("name", "")),
                human_franchise=str(payload.get("human_franchise", "")),
                owner_name=str(payload.get("owner_name", "Franchise Owner")),
                include_retentions=bool(payload.get("include_retentions", True)),
                selected_categories=payload.get("selected_categories") or None,
                custom_rules=payload.get("custom_rules") or None,
                auto_start=bool(payload.get("auto_start", False)),
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(state), 201

    @bp.get("/sessions/<session_id>")
    def get_session(session_id: str):
        try:
            return jsonify(engine.get_session_state(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404

    @bp.get("/rooms/<room_code>")
    def find_room(room_code: str):
        code = room_code.strip().upper()
        for s in engine.list_sessions(50):
            if str(s.get("room_code", "")).upper() == code:
                return jsonify(engine.get_session_state(s["id"]))
        return jsonify({"error": f"No auction room found with code {code}."}), 404

    @bp.delete("/sessions/<session_id>")
    def delete_session(session_id: str):
        ok = engine.delete_session(session_id)
        if not ok:
            return jsonify({"error": "Auction session not found."}), 404
        return jsonify({"deleted": True, "id": session_id})

    @bp.get("/sessions/<session_id>/stream")
    def stream_session(session_id: str):
        """Server-Sent Events (SSE) endpoint for authoritative multiplayer live updates."""
        try:
            initial = engine.get_session_state(session_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404

        def gen() -> Iterator[str]:
            last_ver = int(initial["session"]["version"])
            yield f"event: state\ndata: {json.dumps(initial)}\n\n"
            for _ in range(120):
                new_ver = engine.wait_for_update(session_id, last_ver, timeout=10.0)
                if new_ver > last_ver:
                    last_ver = new_ver
                    try:
                        snap = engine.get_session_state(session_id)
                    except ValueError:
                        break
                    yield f"event: state\ndata: {json.dumps(snap)}\n\n"
                else:
                    yield ": heartbeat\n\n"

        return Response(
            stream_with_context(gen()),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    @bp.post("/sessions/<session_id>/start")
    def start_session(session_id: str):
        try:
            return jsonify(engine.start_session(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/pause")
    def pause_session(session_id: str):
        try:
            return jsonify(engine.pause_session(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/resume")
    def resume_session(session_id: str):
        try:
            return jsonify(engine.resume_session(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/accelerated")
    def accelerated_session(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.set_accelerated(session_id, bool(payload.get("enabled", True))))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/join")
    def join_room(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(
                engine.join_room(
                    session_id=session_id,
                    franchise_name=str(payload.get("franchise_name", "")),
                    holder_name=str(payload.get("holder_name", "Owner")),
                    seat_token=str(payload.get("seat_token", "")),
                )
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/strategy")
    def update_strategy(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(
                engine.set_franchise_strategy(
                    session_id,
                    str(payload.get("franchise_name", "")),
                    str(payload.get("strategy", "balanced")),
                )
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/bid")
    def place_bid(session_id: str):
        payload = request.get_json(silent=True) or {}
        raw_amount = payload.get("amount")
        try:
            return jsonify(
                engine.place_bid(
                    session_id=session_id,
                    franchise_name=str(payload.get("franchise_name", "")),
                    amount=float(raw_amount) if raw_amount is not None else None,
                    seat_token=str(payload.get("seat_token", "")),
                    is_ai=False,
                )
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/ai-step")
    def ai_step(session_id: str):
        try:
            return jsonify(engine.ai_step(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/skip")
    def skip_lot(session_id: str):
        try:
            res = engine.finalize_current_lot(session_id, force_unsold=True)
            nxt = engine.next_lot(session_id)
            nxt["last_resolution"] = res.get("last_resolution")
            return jsonify(nxt)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/finalize")
    def finalize_lot(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.finalize_current_lot(session_id, force_unsold=bool(payload.get("force_unsold", False))))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/rtm")
    def respond_rtm(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(engine.respond_rtm(session_id, bool(payload.get("use_rtm", False))))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/next")
    def next_lot(session_id: str):
        try:
            return jsonify(engine.next_lot(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/unsold-round")
    def unsold_round(session_id: str):
        try:
            return jsonify(engine.start_unsold_round(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/complete")
    def complete_session(session_id: str):
        try:
            return jsonify(engine.complete_session(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.get("/sessions/<session_id>/report")
    def report(session_id: str):
        try:
            return jsonify(engine.get_report(session_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404

    @bp.post("/sessions/<session_id>/playing-xi")
    def playing_xi(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(
                engine.update_playing_xi_roles(
                    session_id,
                    str(payload.get("franchise_name", "")),
                    captain_player_id=payload.get("captain_player_id"),
                    vice_captain_player_id=payload.get("vice_captain_player_id"),
                    wicketkeeper_player_id=payload.get("wicketkeeper_player_id"),
                )
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/sync-npl")
    def sync_npl(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(
                engine.sync_npl_squad_to_game(session_id, str(payload.get("franchise_name", "")))
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/buy-player")
    def buy_player(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            raw_price = payload.get("price")
            return jsonify(
                engine.buy_player_direct(
                    session_id=session_id,
                    franchise_name=str(payload.get("franchise_name", "")),
                    player_id=int(payload.get("player_id", 0)),
                    price=float(raw_price) if raw_price is not None else None,
                )
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/sessions/<session_id>/auto-fill-squad")
    def auto_fill_squad(session_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            raw_size = payload.get("target_squad_size")
            return jsonify(
                engine.auto_buy_needed_players(
                    session_id=session_id,
                    franchise_name=str(payload.get("franchise_name", "")),
                    target_squad_size=int(raw_size) if raw_size is not None else None,
                )
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    return bp
