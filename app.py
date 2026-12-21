import hashlib
import secrets
from datetime import datetime, date
from urllib.parse import urljoin

from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint
from sqlalchemy.exc import IntegrityError

from config import Config
from draw import create_secret_draw

app = Flask(__name__)
app.config.from_object(Config)
db = SQLAlchemy(app)


class Game(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    budget = db.Column(db.String(80))
    event_date = db.Column(db.Date)
    admin_token_hash = db.Column(db.String(64), nullable=False, unique=True)
    is_drawn = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    participants = db.relationship("Participant", backref="game", cascade="all, delete-orphan")


class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    wish = db.Column(db.Text)
    access_token_hash = db.Column(db.String(64), nullable=False, unique=True)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("participant.id"))
    assigned_to = db.relationship("Participant", remote_side=[id], foreign_keys=[assigned_to_id])
    __table_args__ = (UniqueConstraint("game_id", "name", name="uq_participant_name_per_game"),)


class Exclusion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game.id", ondelete="CASCADE"), nullable=False)
    giver_name = db.Column(db.String(100), nullable=False)
    receiver_name = db.Column(db.String(100), nullable=False)


class FixedAssignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.Integer, db.ForeignKey("game.id", ondelete="CASCADE"), nullable=False)
    giver_name = db.Column(db.String(100), nullable=False)
    receiver_name = db.Column(db.String(100), nullable=False)


def token_hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def get_admin_game(game_id, token):
    game = db.session.get(Game, game_id)
    if not game or not secrets.compare_digest(game.admin_token_hash, token_hash(token or "")):
        abort(404)
    return game


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/create", methods=["GET", "POST"])
def create_game():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        participant_rows = [n.strip() for n in request.form.get("participants", "").splitlines() if n.strip()]
        parsed_people = []
        for row in participant_rows:
            if "|" in row:
                name, wish = [part.strip() for part in row.split("|", 1)]
            else:
                name, wish = row, ""
            if name:
                parsed_people.append((name, wish))
        names = [name for name, _wish in parsed_people]
        budget = request.form.get("budget", "").strip()
        date_raw = request.form.get("event_date", "").strip()
        if not title:
            flash("Укажи название игры.", "danger")
            return render_template("create_game.html")
        if len(names) < 3:
            flash("Для жеребьёвки нужно минимум 3 участника.", "danger")
            return render_template("create_game.html")
        if len(names) != len(set(name.casefold() for name in names)):
            flash("Имена участников должны быть уникальными.", "danger")
            return render_template("create_game.html")
        try:
            event_date = date.fromisoformat(date_raw) if date_raw else None
        except ValueError:
            event_date = None

        admin_token = secrets.token_urlsafe(32)
        game = Game(title=title, budget=budget or None, event_date=event_date,
                    admin_token_hash=token_hash(admin_token))
        db.session.add(game)
        db.session.flush()

        raw_links = []
        participants_by_name = {}
        for name, wish in parsed_people:
            access_token = secrets.token_urlsafe(32)
            participant = Participant(game_id=game.id, name=name, wish=wish or None,
                                       access_token_hash=token_hash(access_token))
            db.session.add(participant)
            participants_by_name[name.casefold()] = participant
            raw_links.append((name, access_token))

        fixed_raw = request.form.get("fixed_assignments", "").splitlines()
        for line in fixed_raw:
            if ">" not in line:
                continue
            giver, receiver = [part.strip() for part in line.split(">", 1)]
            if giver.casefold() in participants_by_name and receiver.casefold() in participants_by_name:
                db.session.add(FixedAssignment(game_id=game.id, giver_name=giver, receiver_name=receiver))

        exclusions_raw = request.form.get("exclusions", "").splitlines()
        for line in exclusions_raw:
            if ">" not in line:
                continue
            giver, receiver = [part.strip() for part in line.split(">", 1)]
            if giver.casefold() in participants_by_name and receiver.casefold() in participants_by_name and giver.casefold() != receiver.casefold():
                db.session.add(Exclusion(game_id=game.id, giver_name=giver, receiver_name=receiver))

        db.session.commit()
        links_payload = "|".join(f"{name}::{token}" for name, token in raw_links)
        admin_url = url_for("game_admin", game_id=game.id, admin_token=admin_token, _external=True)
        return render_template("game_admin.html", game=game, admin_token=admin_token,
                               admin_url=admin_url, links=raw_links,
                               links_payload=links_payload, created=True)
    return render_template("create_game.html")


@app.route("/game/<int:game_id>/<admin_token>", methods=["GET", "POST"])
def game_admin(game_id, admin_token):
    game = get_admin_game(game_id, admin_token)
    if request.method == "POST":
        if game.is_drawn:
            flash("Жеребьёвка уже проведена.", "warning")
            return redirect(url_for("game_admin", game_id=game.id, admin_token=admin_token))
        exclusions = {(e.giver_name, e.receiver_name)
                      for e in Exclusion.query.filter_by(game_id=game.id).all()}
        fixed_assignments = {a.giver_name: a.receiver_name
                             for a in FixedAssignment.query.filter_by(game_id=game.id).all()}
        people = game.participants
        try:
            mapping = create_secret_draw([p.name for p in people], exclusions, fixed_assignments)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("game_admin", game_id=game.id, admin_token=admin_token))
        by_name = {p.name: p for p in people}
        for giver, receiver in mapping.items():
            by_name[giver].assigned_to_id = by_name[receiver].id
        game.is_drawn = True
        db.session.commit()
        flash("Жеребьёвка успешно проведена! Разошли участникам их личные ссылки.", "success")
        return redirect(url_for("game_admin", game_id=game.id, admin_token=admin_token))

    links = []
    if not game.is_drawn:
        links = []
    return render_template("game_admin.html", game=game, admin_token=admin_token,
                           links=links, created=False)


@app.route("/s/<access_token>")
def participant_page(access_token):
    participant = Participant.query.filter_by(access_token_hash=token_hash(access_token)).first()
    if not participant or not participant.game.is_drawn or not participant.assigned_to:
        abort(404)
    return render_template("participant.html", participant=participant,
                           recipient=participant.assigned_to, game=participant.game)


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
