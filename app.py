# =====================
# IMPORT
# =====================

from flask import Flask, request, redirect, render_template, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import timedelta, datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
import os
import sys
import secrets

print(sys.executable)
print(sys.version)

app = Flask(__name__)
app.config["SECRET_KEY"] = secrets.token_hex(32)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config['DEBUG'] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

print("Config Loader")
print("DB Initialized")
# =====================
# LOGIN MANAGER
# =====================

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

csrf = CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, default_limits=[])

app.permanent_session_lifetime = timedelta(days=7)

# =====================
# MODELS
# =====================

class User(db.Model, UserMixin):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

    notes = db.relationship("Note", backref="user", lazy=True)

class Note(db.Model):
    __tablename__ = "note"

    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


class Support(db.Model):
    __tablename__ = "support"

    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text,  nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default="Open")
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    type = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    date = db.Column(db.Date, nullable=False)
# =====================
# LOGIN REQUIRED
# =====================
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

# =====================
# ROUTES
# =====================

@app.route("/")
def dashboard():
    user = None
    if "user_id" not in session:
        return render_template("dashboard.html",
                                transactions=[],
                                balance=0,
                                total_income=0,
                                total_expense=0,
                                user="Guest",
                                notes=[])
    
    user = db.session.get(User, session["user_id"])

    transaction = Transaction.query.filter_by(user_id=session["user_id"]).all()

    total_income = sum(t.amount for t in transaction if t.type == "income")
    total_expense = sum(t.amount for t in transaction if t.type == "expense")
    balance = total_income - total_expense

    if session.get("user_id"):
        user = db.session.get(User, session["user_id"])

    total_income = sum(t.amount for t in transaction if t.type == "income")
    total_expense = sum(t.amount for t in transaction if t.type == "expense")
    balance = total_income - total_expense

    notes = []
    if user:
        notes = Note.query.filter_by(user_id=user.id)\
                          .order_by(Note.created_at.desc())\
                          .all()

    return render_template("dashboard.html",
                           transaction=transaction,
                           total_income=total_income,
                           total_expense=total_expense,
                           user=user,
                           notes=notes)


@app.route("/test")
def test():
    return str(current_user)
@limiter.limit("5 per minute")


@app.route("/login", methods=["GET", "POST"])
def login():
    print("LOGIN ROUTE HIT - METHOD:", request.method)
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            session.permanent= True
            return redirect("/")

        flash("Username or Password is incorrect!", "error")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        existing_user =  User.query.filter_by(username=username).first()

        if existing_user:
            flash("Username already exist!", "error")
            return render_template("register.html")

        hashed_password = generate_password_hash(password)

        new_user = User(username=username, password=hashed_password)

        db.session.add(new_user)
        db.session.commit()

        flash("Registration Success! now try to Login!", "success")
        return redirect("/login")

    return render_template("register.html")


@app.route("/add_transaction", methods=["POST"])
def add_transaction():
    if "user_id" not in session:
        return redirect("/login")

    new_transaction = Transaction(user_id=session["user_id"], type=type, category=category, amount=amount, description=description, date=date)

    type = request.form.get("type")
    category = request.form.get("category")
    amount = float(request.form.get("amount"))
    description = request.form.get("description")
    date = datetime.strptime(request.form.get("date"), "%Y-%m_d")

    db.session.add(new_transaction)
    db.session.commit()

    return redirect("/")


@app.route("/add_note", methods=["POST"])
@login_required
def add_note():
    text = request.form.get("note")

    if not text:
        flash("Note cannot be empty!", "error")
        return redirect("/dashboard")

    new_note = Note(text=text, user_id=session["user_id"])

    db.session.add(new_note)
    db.session.commit()

    return redirect("/dashboard")


@app.route("/delete_note/<int:id>", methods=["POST"])
@login_required
def delete_note(id):
    note = db.session.get(Note, id)

    if not note:
        return "Not Found", 404

    if note.user_id != session["user_id"]:
        return "Unauthorized", 403

    db.session.delete(note)
    db.session.commit()

    flash("Note deleted!", "success")
    return redirect("/")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/")


@app.route("/support", methods=["GET", "POST"])
@login_required
def support():
    if request.method == "POST":
        subject = request.form.get("subject")
        message = request.form.get("message")

        if not subject or not message:
            flash("All fields required!", "error")
            return redirect("/support")

        new_support = Support(
            subject=subject,
            message=message,
            user_id=session["user_id"]
        )

        db.session.add(new_support)
        db.session.commit()

        flash("Support sent!", "success")
        return redirect("/dashboard")

    return render_template("support.html")

# =====================

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(debug=False)
