"""Team Availability Tracker - Flask + SQLite.

GET   /members        all team members as JSON
PATCH /members/<id>   set a member's availability: {"available": true | false}
"""
import os

from flask import Flask, g, jsonify, render_template, request

import team_db


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(DATABASE=os.path.join(app.root_path, "team.db"))
    if test_config:
        app.config.update(test_config)

    team_db.init_db(app.config["DATABASE"])

    def get_db():
        if "db" not in g:
            g.db = team_db.connect(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    # ---------- routes ----------
    @app.route("/")
    def home():
        return render_template("index.html")

    @app.route("/members", methods=["GET"])
    def list_members():
        return jsonify(team_db.list_members(get_db()))

    @app.route("/members/<int:member_id>", methods=["PATCH"])
    def update_member(member_id):
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or "available" not in data:
            return jsonify({"error": 'Send JSON like {"available": true}.'}), 400
        # Only a real true/false is accepted ("true", 1 and null are rejected)
        if not isinstance(data["available"], bool):
            return jsonify({"error": '"available" must be true or false.'}), 400

        member = team_db.set_availability(get_db(), member_id, data["available"])
        if member is None:
            return jsonify({"error": "Member not found."}), 404
        return jsonify(member)

    # ---------- JSON errors for the API ----------
    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/members"):
            return jsonify({"error": "Member not found."}), 404
        return err

    @app.errorhandler(405)
    def method_not_allowed(err):
        if request.path.startswith("/members"):
            return jsonify({"error": "Method not allowed."}), 405
        return err

    @app.after_request
    def add_security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'"
        )
        resp.headers["Cache-Control"] = "no-store" if request.path.startswith("/members") else "no-cache"
        return resp

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
