"""Botany Buddy as one Flask app.  Run: python app.py"""
import os, secrets, sys
from datetime import date
from functools import wraps
from dotenv import load_dotenv
load_dotenv()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services"))
import bcrypt
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, session
from PIL import Image
import care, db, service

app = Flask(__name__)
def load_secret_key():
    """Use SECRET_KEY from .env; otherwise create one once and keep it, so logins survive restarts."""
    key = os.getenv("SECRET_KEY", "").strip()
    if key and not key.startswith("change-me"):
        return key
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    return open(path).read().strip()

app.config.update(SECRET_KEY=load_secret_key(), MAX_CONTENT_LENGTH=5 * 1024 * 1024,
                  PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30)
UPLOADS = os.path.join(app.root_path, "uploads", "plants")

def csrf():
    return session.setdefault("csrf", secrets.token_hex(32))
app.jinja_env.globals["csrf"] = csrf

def login_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if "id" not in session:
            if request.path.startswith("/api/"):
                return jsonify(error="Not logged in"), 401
            return redirect("/login")
        return view(*a, **kw)
    return wrapper

@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf") or request.headers.get("X-CSRF", "")
        if not secrets.compare_digest(sent.encode(), session.get("csrf", "").encode() or b"-"):
            abort(400, "Your session expired. Go back and try again.")

def log_in(user_id, name, email):
    session.clear()
    session.update(id=user_id, username=name, email=email)
    session.permanent = True
    return redirect("/dashboard")

@app.get("/")
def home():
    potd = None
    try:
        rows = db._query("SELECT title, scientific_name, ovr1, image FROM plant ORDER BY title")
        potd = rows[(date.today().timetuple().tm_yday - 1) % len(rows)] if rows else None
    except Exception:
        app.logger.exception("plant of the day unavailable")
    return render_template("home.html", potd=potd)

@app.get("/about")
def about():
    return render_template("aboutus.html")

@app.get("/contact")
def contact():
    return render_template("contactus.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        rows = db._query("SELECT id, first_name, password FROM users WHERE email = ?",
                         (request.form.get("email", "").strip(),))
        password = request.form.get("password", "").encode()[:72]
        if rows and bcrypt.checkpw(password, rows[0]["password"].replace("$2y$", "$2b$", 1).encode()):
            return log_in(rows[0]["id"], rows[0]["first_name"], request.form["email"].strip())
        flash("Wrong email or password.")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = {k: request.form.get(k, "") for k in ("firstName", "lastName", "email", "password", "confirmPassword", "experience")}
        email = f["email"].strip()
        if not all(f.values()) or "@" not in email:
            flash("All fields are required, with a valid email.")
        elif f["password"] != f["confirmPassword"] or len(f["password"]) < 8:
            flash("Passwords must match and be at least 8 characters.")
        elif db._query("SELECT id FROM users WHERE email = ?", (email,)):
            flash("This email is already registered.")
        else:
            hashed = bcrypt.hashpw(f["password"].encode()[:72], bcrypt.gensalt()).decode()
            db._execute("INSERT INTO users (first_name, last_name, email, password, experience_level) VALUES (?,?,?,?,?)",
                        (f["firstName"].strip(), f["lastName"].strip(), email, hashed, f["experience"]))
            user = db._query("SELECT id FROM users WHERE email = ?", (email,))[0]
            return log_in(user["id"], f["firstName"].strip(), email)
    return render_template("register.html")

@app.post("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", catalog=[c["title"] for c in db.get_catalog()])

def save_photo(f, folder="plants"):
    if not f or not f.filename:
        return None
    try:
        kind = Image.open(f.stream).format
        ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[kind]
    except Exception:
        raise ValueError("Please upload a JPG, PNG or WebP image.")
    f.stream.seek(0)
    target = os.path.join(app.root_path, "uploads", folder)
    os.makedirs(target, exist_ok=True)
    name = f"{secrets.token_hex(12)}.{ext}"
    f.save(os.path.join(target, name))
    return f"uploads/{folder}/{name}"

@app.post("/add_plant")
@login_required
def add_plant():
    form = request.form
    title = form.get("plant_title", "").strip()[:150]
    nickname = form.get("nickname", "").strip() or title
    every = form.get("water_every_days", 7, type=int)
    if not nickname or len(nickname) > 100 or not 1 <= every <= 90:
        flash("Give a name (max 100 characters) and an interval of 1-90 days.")
        return redirect("/dashboard")
    try:
        photo = save_photo(request.files.get("photo"))
    except ValueError as e:
        flash(str(e))
        return redirect("/dashboard")
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO user_plants (user_id, nickname, plant_title, water_every_days, last_watered, location_type, smart_interval, photo, share_token) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (session["id"], nickname, title or None, every, date.today(),
                     "outdoor" if form.get("location_type") == "outdoor" else "indoor",
                     1 if form.get("smart_interval") else 0, photo, secrets.token_hex(8)))
        plant_id = cur.lastrowid
        for kind, days in (("fertilize", 30), ("prune", 90), ("repot", 365)):
            cur.execute("INSERT INTO care_schedule (plant_id, care_type, every_days, last_done) VALUES (?,?,?,?)",
                        (plant_id, kind, days, date.today()))
        conn.commit()
    finally:
        conn.close()
    flash(f"Added {nickname} to your garden!")
    back = form.get("redirect", "")
    return redirect(back if back.startswith("/plants") else "/dashboard")

def owned_plant():
    rows = db._query("SELECT id, photo FROM user_plants WHERE id = ? AND user_id = ?",
                     (request.form.get("plant_id", 0, type=int), session["id"]))
    return rows[0] if rows else abort(404)

@app.post("/api/water")
@login_required
def water():
    plant, kind, today = owned_plant(), request.form.get("care_type", "water"), date.today()
    if kind not in ("water", "fertilize", "prune", "repot"):
        return jsonify(error="Unknown care type"), 400
    if kind == "water":
        db._execute("UPDATE user_plants SET last_watered = ? WHERE id = ?", (today, plant["id"]))
    else:
        db._execute("UPDATE care_schedule SET last_done = ? WHERE plant_id = ? AND care_type = ?", (today, plant["id"], kind))
    if not db._query("SELECT 1 FROM care_log WHERE plant_id = ? AND care_type = ? AND done_on = ?", (plant["id"], kind, today)):
        db._execute("INSERT INTO care_log (user_id, plant_id, care_type, done_on) VALUES (?,?,?,?)", (session["id"], plant["id"], kind, today))
    return jsonify(ok=True)

@app.post("/api/delete")
@login_required
def delete_plant():
    plant = owned_plant()
    photos = [plant["photo"]] + [r["photo"] for r in db._query("SELECT photo FROM plant_journal WHERE plant_id = ?", (plant["id"],))]
    db._execute("DELETE FROM user_plants WHERE id = ?", (plant["id"],))
    for photo in photos:
        remove_upload(photo)
    return jsonify(ok=True)

@app.get("/api/dashboard")
@login_required
def api_dashboard():
    return jsonify(service.load_state(session["id"]))

@app.get("/api/calendar")
@login_required
def api_calendar():
    try:
        year, month = map(int, (request.args.get("month") or date.today().strftime("%Y-%m")).split("-"))
        date(year, month, 1)
    except ValueError:
        return jsonify(error="Bad month"), 400
    return jsonify(service.load_calendar(session["id"], year, month))

@app.get("/api/catalog_intervals")
@login_required
def api_intervals():
    return jsonify(service.catalog_intervals())

@app.get("/uploads/<any(plants, journal):folder>/<name>")
def uploaded(folder, name):
    return send_from_directory(os.path.join(app.root_path, "uploads", folder), name)

def remove_upload(rel):
    if rel and rel.startswith("uploads/") and ".." not in rel:
        path = os.path.join(app.root_path, rel)
        if os.path.isfile(path):
            os.remove(path)

def my_plant(plant_id):
    rows = db._query("SELECT * FROM user_plants WHERE id = ? AND user_id = ?", (plant_id, session["id"]))
    return rows[0] if rows else abort(404)

@app.get("/plant/<int:plant_id>")
@login_required
def plant_page(plant_id):
    plant = my_plant(plant_id)
    info = db._query("SELECT * FROM plant WHERE title = ? LIMIT 1", (plant["plant_title"],))
    sched = {"fertilize": 30, "prune": 90, "repot": 365}
    sched.update({r["care_type"]: r["every_days"] for r in db._query("SELECT care_type, every_days FROM care_schedule WHERE plant_id = ?", (plant_id,))})
    live = next((p for p in service.load_state(session["id"])["plants"] if p["id"] == plant_id), None)
    return render_template("plant.html", url=request.url_root + "p/" + (plant["share_token"] or ""), plant=plant, info=info[0] if info else None, sched=sched, live=live,
                           catalog=[c["title"] for c in db.get_catalog()],
                           journal=db._query("SELECT * FROM plant_journal WHERE plant_id = ? ORDER BY created_at DESC, id DESC", (plant_id,)),
                           history=db._query("SELECT care_type, done_on FROM care_log WHERE plant_id = ? ORDER BY done_on DESC, id DESC LIMIT 15", (plant_id,)))

@app.post("/plant/<int:plant_id>/update")
@login_required
def update_plant(plant_id):
    old, f = my_plant(plant_id), request.form
    back = redirect(f"/plant/{plant_id}")
    name = f.get("nickname", "").strip()
    every = f.get("water_every_days", 0, type=int)
    limits = {"fertilize": (1, 365), "prune": (1, 730), "repot": (30, 1825)}
    days = {k: f.get("every_" + k, 0, type=int) for k in limits}
    if not name or len(name) > 100 or not 1 <= every <= 90 or any(not lo <= days[k] <= hi for k, (lo, hi) in limits.items()):
        flash("Check the name and intervals.")
        return back
    try:
        photo = save_photo(request.files.get("photo"))
    except ValueError as e:
        flash(str(e))
        return back
    db._execute("UPDATE user_plants SET nickname=?, plant_title=?, water_every_days=?, location_type=?, smart_interval=?, photo=? WHERE id=?",
                (name, f.get("plant_title", "")[:150] or None, every, "outdoor" if f.get("location_type") == "outdoor" else "indoor",
                 1 if f.get("smart_interval") else 0, photo or old["photo"], plant_id))
    if photo:
        remove_upload(old["photo"])
    for kind, n in days.items():
        db._execute("INSERT INTO care_schedule (plant_id, care_type, every_days, last_done) VALUES (?,?,?,?) ON CONFLICT(plant_id, care_type) DO UPDATE SET every_days=excluded.every_days",
                    (plant_id, kind, n, date.today()))
    flash("Changes saved.")
    return back

@app.post("/plant/<int:plant_id>/journal")
@login_required
def journal_add(plant_id):
    my_plant(plant_id)
    back = redirect(f"/plant/{plant_id}#journal")
    note = request.form.get("note", "").strip()
    try:
        if len(note) > 1000:
            raise ValueError("Notes can be at most 1000 characters.")
        photo = save_photo(request.files.get("photo"), "journal")
        if not note and not photo:
            raise ValueError("Write a note or choose a photo.")
    except ValueError as e:
        flash(str(e))
        return back
    db._execute("INSERT INTO plant_journal (plant_id, user_id, note, photo) VALUES (?,?,?,?)", (plant_id, session["id"], note or None, photo))
    flash("Journal entry saved.")
    return back

@app.post("/journal/<int:entry_id>/delete")
@login_required
def journal_delete(entry_id):
    rows = db._query("SELECT plant_id, photo FROM plant_journal WHERE id = ? AND user_id = ?", (entry_id, session["id"]))
    if not rows:
        abort(404)
    db._execute("DELETE FROM plant_journal WHERE id = ?", (entry_id,))
    remove_upload(rows[0]["photo"])
    return redirect(f"/plant/{rows[0]['plant_id']}#journal")

import chat, doctor, identify, mailer, reminders, weather

for _page in ("calendar", "stats", "doctor", "identify", "assistant"):
    app.add_url_rule(f"/{_page}", _page, login_required(lambda n=_page: render_template(n + ".html")))

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    s = db.get_user_settings(session["id"])
    if request.method == "POST":
        f = request.form
        lat, lon = f.get("latitude", type=float), f.get("longitude", type=float)
        city = f.get("city", "").strip()[:120]
        if not city or lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            city = lat = lon = None
        public = 1 if f.get("garden_public") else 0
        token = s.get("share_token") or (secrets.token_hex(8) if public else None)
        values = (city, lat, lon, 1 if f.get("email_reminders") else 0, public, token)
        db._execute("INSERT INTO user_settings (user_id, city, latitude, longitude, email_reminders, garden_public, share_token) VALUES (?,?,?,?,?,?,?) "
                    "ON CONFLICT(user_id) DO UPDATE SET city=excluded.city, latitude=excluded.latitude, longitude=excluded.longitude, "
                    "email_reminders=excluded.email_reminders, garden_public=excluded.garden_public, share_token=excluded.share_token",
                    (session["id"], *values))
        flash("Settings saved.")
        return redirect("/settings")
    url = request.url_root + "garden/" + s["share_token"] if s.get("share_token") else ""
    return render_template("settings.html", s=s, url=url)

@app.get("/plants")
def plants():
    search, show_all = request.args.get("search", "").strip(), request.args.get("show_all") == "1"
    if search:
        rows = db._query("SELECT * FROM plant WHERE title LIKE ? OR scientific_name LIKE ?", (f"%{search}%",) * 2)
    elif show_all:
        rows = db._query("SELECT * FROM plant ORDER BY title")
    else:
        rows = db._query("SELECT * FROM plant WHERE title IN ('Swiss Cheese Plant', 'Holy Basil (Tulsi)', 'Snake Plant')")
    return render_template("plants.html", plants=rows, search=search, show_all=show_all)

@app.get("/api/stats")
@login_required
def api_stats():
    return jsonify(service.load_stats(session["id"]))

@app.get("/api/geocode")
@login_required
def api_geocode():
    return jsonify(results=weather.geocode(request.args.get("q", "")[:80]))

@app.get("/api/doctor_symptoms")
@login_required
def api_symptoms():
    return jsonify(symptoms=[{"id": k, "label": v} for k, v in doctor.SYMPTOMS.items()])

@app.post("/api/doctor")
@login_required
def api_doctor():
    chosen = (request.get_json(silent=True) or {}).get("symptoms")
    if not isinstance(chosen, list) or not chosen:
        return jsonify(error="Pick at least one symptom."), 400
    return jsonify(causes=doctor.diagnose(chosen))

@app.post("/api/chat")
@login_required
def api_chat():
    system = chat.build_system_prompt(session["username"], service.load_state(session["id"])["plants"])
    try:
        reply = chat.ask((request.get_json(silent=True) or {}).get("messages"), system,
                         os.getenv("ANTHROPIC_API_KEY", ""), os.getenv("CHAT_MODEL", "claude-haiku-5-5"))
    except chat.NotConfigured:
        return jsonify(error="not_configured", message="Add ANTHROPIC_API_KEY to .env and restart."), 503
    except chat.ChatError as e:
        return jsonify(error="chat_failed", message=str(e)), 502
    return jsonify(reply=reply)

@app.post("/api/identify")
@login_required
def api_identify():
    f = request.files.get("image")
    if not f:
        return jsonify(error="No photo received."), 400
    try:
        found = identify.identify(f.read(), f.filename, f.mimetype, os.getenv("PLANTNET_API_KEY", ""))
    except identify.NotConfigured:
        return jsonify(error="not_configured", message="Add PLANTNET_API_KEY to .env and restart."), 503
    except identify.IdentifyError as e:
        return jsonify(error="identify_failed", message=str(e)), 502
    for item in found:
        row = db.find_catalog_by_scientific(item["scientific_name"])
        item.update(catalog_title=row and row["title"], catalog_image=row and row["image"],
                    suggested_interval=care.parse_water_interval(row["req"]) if row else None)
    return jsonify(results=found)

@app.post("/api/reminder_test")
@login_required
def api_reminder_test():
    return jsonify(reminders.send_for_user(db.get_user(session["id"]), only_if_tasks=False))

@app.post("/contact")
def contact_submit():
    f = request.form
    name, email, message = (f.get(k, "").strip() for k in ("name", "email", "message"))
    if f.get("website"):
        pass  # spam trap: save nothing
    elif not (0 < len(name) <= 120 and "@" in email and len(email) <= 150 and 0 < len(message) <= 2000):
        flash("Please fill in your name, a valid email and a message.")
        return redirect("/contact")
    else:
        db._execute("INSERT INTO contact_messages (user_id, name, email, message) VALUES (?,?,?,?)",
                    (session.get("id"), name, email, message))
    flash("Thank you! Your message has been sent.")
    return redirect("/contact")

def is_admin():
    """Admin = an email listed in ADMIN_EMAILS, or (if none is set) the first account created."""
    if "id" not in session:
        return False
    me = db.get_user(session["id"]).get("email", "").strip().lower()
    admins = [e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()]
    if admins:
        return me in admins
    first = db._query("SELECT MIN(id) AS n FROM users")[0]["n"]
    return session["id"] == first

app.jinja_env.globals["is_admin"] = is_admin

@app.errorhandler(403)
def forbidden(e):
    return ("<h2>Admin access only</h2><p>Add your login email to ADMIN_EMAILS in the .env file "
            "(for example <code>ADMIN_EMAILS=you@example.com</code>), restart the app, then open /admin again.</p>"
            "<p><a href='/dashboard'>Back to dashboard</a></p>"), 403

PLANT_FIELDS = ("scientific_name", "ovr1", "ovr2", "req", "image", "tip1", "tip2", "tip3", "tip4")

@app.route("/admin", methods=["GET", "POST"])
@login_required
def admin():
    if not is_admin():
        abort(403)
    if request.method == "POST":
        title = request.form.get("title", "").strip()[:150]
        if request.form.get("action") == "delete":
            db._execute("DELETE FROM plant WHERE title = ?", (title,))
            flash("Plant deleted.")
        elif title:
            values = [request.form.get(k, "").strip() for k in PLANT_FIELDS]
            if db._query("SELECT 1 FROM plant WHERE title = ?", (title,)):
                sets = ", ".join(f"{k}=?" for k in PLANT_FIELDS)
                db._execute(f"UPDATE plant SET {sets} WHERE title = ?", (*values, title))
            else:
                db._execute(f"INSERT INTO plant (title, {', '.join(PLANT_FIELDS)}) VALUES ({', '.join(['?'] * 10)})", (title, *values))
            flash("Plant saved.")
        return redirect("/admin")
    rows = db._query("SELECT * FROM plant ORDER BY title")
    edit = next((r for r in rows if r["title"] == request.args.get("edit")), {})
    return render_template("admin.html", plants=rows, edit=edit, fields=PLANT_FIELDS,
                           messages=db._query("SELECT name, email, message FROM contact_messages ORDER BY id DESC"))

@app.route("/garden/<token>", methods=["GET", "POST"])
def public_garden(token):
    rows = db._query("SELECT s.user_id, u.first_name FROM user_settings s JOIN users u ON u.id = s.user_id "
                     "WHERE s.share_token = ? AND s.garden_public = 1", (token,))
    if not rows:
        abort(404)
    owner, me = rows[0]["user_id"], session.get("id")
    liked = bool(me and db._query("SELECT 1 FROM garden_likes WHERE owner_id = ? AND liker_id = ?", (owner, me)))
    if request.method == "POST":
        if not me:
            return redirect("/login")
        body = request.form.get("body", "").strip()[:500]
        if request.form.get("action") == "like":
            sql = "DELETE FROM garden_likes WHERE owner_id = ? AND liker_id = ?" if liked else "INSERT INTO garden_likes (owner_id, liker_id) VALUES (?, ?)"
            db._execute(sql, (owner, me))
        elif body:
            db._execute("INSERT INTO garden_comments (owner_id, author_id, author_name, body) VALUES (?,?,?,?)",
                        (owner, me, session["username"], body))
        return redirect(f"/garden/{token}")
    return render_template("garden.html", name=rows[0]["first_name"], plants=db.get_user_plants(owner), liked=liked,
                           likes=db._query("SELECT COUNT(*) AS n FROM garden_likes WHERE owner_id = ?", (owner,))[0]["n"],
                           comments=db._query("SELECT author_name, body FROM garden_comments WHERE owner_id = ? ORDER BY id DESC LIMIT 50", (owner,)))

@app.get("/p/<token>")
def public_plant(token):
    rows = db._query("SELECT * FROM user_plants WHERE share_token = ?", (token,))
    if not rows:
        abort(404)
    return render_template("simple.html", heading=rows[0]["nickname"], plants=rows)

def setup_database():
    """Create any missing tables and catalogue columns. Safe to run every start."""
    conn = db.get_connection()
    try:
        with open(os.path.join(app.root_path, "schema.sql"), encoding="utf-8") as f:
            conn.executescript(f.read())
        have = {r[1] for r in conn.execute("PRAGMA table_info(plant)")}
        for col in ["ovr2"] + [f"tip{i}{s}" for i in range(1, 5) for s in ("", "_icon")]:
            if col not in have:
                conn.execute(f"ALTER TABLE plant ADD COLUMN {col} TEXT")
        seed = os.path.join(app.root_path, "catalogue.csv")
        if os.path.exists(seed) and not conn.execute("SELECT 1 FROM plant LIMIT 1").fetchone():
            import csv
            with open(seed, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    cols = [c for c in row if c in {r[1] for r in conn.execute("PRAGMA table_info(plant)")} and c != "id"]
                    conn.execute(f"INSERT INTO plant ({','.join(chr(34) + c + chr(34) for c in cols)}) VALUES ({','.join('?' * len(cols))})",
                                 [row[c] for c in cols])
        conn.commit()
    finally:
        conn.close()

setup_database()

@app.cli.command("init-db")
def init_db():
    setup_database()
    print("Tables ready.")

@app.cli.command("send-reminders")
def send_reminders():
    print(reminders.send_due_reminders())

if __name__ == "__main__":
    app.run(port=5000)
