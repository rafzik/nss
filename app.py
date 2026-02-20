from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-this-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    date = db.Column(db.String(50), nullable=False)
    time = db.Column(db.String(50), nullable=False)
    venue = db.Column(db.String(200), nullable=False)


class Setting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=True)


# Helper functions for settings

def get_setting(key, default=None):
    s = Setting.query.filter_by(key=key).first()
    return s.value if s else default


def set_setting(key, value):
    s = Setting.query.filter_by(key=key).first()
    if not s:
        s = Setting(key=key, value=value)
        db.session.add(s)
    else:
        s.value = value
    db.session.commit()


def require_admin(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin_logged_in'):
            flash('Please log in as admin to access this page.', 'warning')
            return redirect(url_for('admin_login', next=request.path))
        return f(*args, **kwargs)
    return wrapper

@app.before_request
def initialize():
    print("Runs before every request")
    db.create_all()

    # Default images
    defaults = {
        'logo_url': 'https://via.placeholder.com/140x50?text=Company+Logo',
        'banner_url': 'https://via.placeholder.com/1400x300/000000/FFFFFF?text=Top+Banner+Image',
        'overlay_url': 'https://via.placeholder.com/80x80/ffcc00/000000?text=*',
        'admin_username': 'admin',
        # password: admin123
        'admin_password_hash': generate_password_hash('admin123')
    }

    for k, v in defaults.items():
        if Setting.query.filter_by(key=k).first() is None:
            db.session.add(Setting(key=k, value=v))
    db.session.commit()

    # Seed one example event if none exists
    if Event.query.count() == 0:
        sample = [
            Event(title='Opening Ceremony', description='Kickoff and welcome session.', date='2026-03-01', time='09:00 AM', venue='Main Hall'),
            Event(title='Keynote', description='Inspirational keynote speech.', date='2026-03-01', time='10:30 AM', venue='Auditorium'),
            Event(title='Networking Lunch', description='Meet and greet over lunch.', date='2026-03-01', time='12:30 PM', venue='Cafeteria'),
        ]
        db.session.add_all(sample)
        db.session.commit()


# Public routes
@app.route('/')
def index():
    events = Event.query.order_by(Event.id.asc()).all()
    logo_url = get_setting('logo_url')
    banner_url = get_setting('banner_url')
    overlay_url = get_setting('overlay_url')
    return render_template('index.html', events=events, logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


@app.route('/event/<int:event_id>')
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)
    logo_url = get_setting('logo_url')
    banner_url = get_setting('banner_url')
    overlay_url = get_setting('overlay_url')
    return render_template('event_detail.html', event=event, logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


# Admin auth
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        stored_user = get_setting('admin_username', 'admin')
        stored_hash = get_setting('admin_password_hash')
        if username == stored_user and stored_hash and check_password_hash(stored_hash, password):
            session['admin_logged_in'] = True
            flash('Logged in successfully.', 'success')
            next_url = request.args.get('next') or url_for('admin_dashboard')
            return redirect(next_url)
        else:
            flash('Invalid credentials.', 'danger')
    logo_url = get_setting('logo_url')
    banner_url = get_setting('banner_url')
    overlay_url = get_setting('overlay_url')
    return render_template('admin_login.html', logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


@app.route('/admin/logout')
@require_admin
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Logged out.', 'info')
    return redirect(url_for('index'))


# Admin dashboard
@app.route('/admin')
@require_admin
def admin_dashboard():
    events = Event.query.order_by(Event.id.asc()).all()
    logo_url = get_setting('logo_url')
    banner_url = get_setting('banner_url')
    overlay_url = get_setting('overlay_url')
    return render_template('admin_dashboard.html', events=events, logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


# CRUD for events
@app.route('/admin/events/new', methods=['GET', 'POST'])
@require_admin
def admin_event_new():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        date = request.form.get('date', '').strip()
        time = request.form.get('time', '').strip()
        venue = request.form.get('venue', '').strip()
        if not title or not date or not time or not venue:
            flash('Title, date, time, and venue are required.', 'warning')
        else:
            event = Event(title=title, description=description, date=date, time=time, venue=venue)
            db.session.add(event)
            db.session.commit()
            flash('Event created.', 'success')
            return redirect(url_for('admin_dashboard'))
    logo_url = get_setting('logo_url')
    banner_url = get_setting('banner_url')
    overlay_url = get_setting('overlay_url')
    return render_template('admin_event_form.html', mode='new', event=None, logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


@app.route('/admin/events/<int:event_id>/edit', methods=['GET', 'POST'])
@require_admin
def admin_event_edit(event_id):
    event = Event.query.get_or_404(event_id)
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        date = request.form.get('date', '').strip()
        time = request.form.get('time', '').strip()
        venue = request.form.get('venue', '').strip()
        if not title or not date or not time or not venue:
            flash('Title, date, time, and venue are required.', 'warning')
        else:
            event.title = title
            event.description = description
            event.date = date
            event.time = time
            event.venue = venue
            db.session.commit()
            flash('Event updated.', 'success')
            return redirect(url_for('admin_dashboard'))
    logo_url = get_setting('logo_url')
    banner_url = get_setting('banner_url')
    overlay_url = get_setting('overlay_url')
    return render_template('admin_event_form.html', mode='edit', event=event, logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


@app.route('/admin/events/<int:event_id>/delete', methods=['POST'])
@require_admin
def admin_event_delete(event_id):
    event = Event.query.get_or_404(event_id)
    db.session.delete(event)
    db.session.commit()
    flash('Event deleted.', 'info')
    return redirect(url_for('admin_dashboard'))


# Admin settings for images (logo, banner, overlay)
@app.route('/admin/settings', methods=['GET', 'POST'])
@require_admin
def admin_settings():
    if request.method == 'POST':
        logo_url = request.form.get('logo_url', '').strip()
        banner_url = request.form.get('banner_url', '').strip()
        overlay_url = request.form.get('overlay_url', '').strip()
        if logo_url:
            set_setting('logo_url', logo_url)
        if banner_url:
            set_setting('banner_url', banner_url)
        if overlay_url:
            set_setting('overlay_url', overlay_url)
        flash('Settings updated.', 'success')
        return redirect(url_for('admin_settings'))

    data = {
        'logo_url': get_setting('logo_url'),
        'banner_url': get_setting('banner_url'),
        'overlay_url': get_setting('overlay_url'),
    }
    logo_url = data['logo_url']
    banner_url = data['banner_url']
    overlay_url = data['overlay_url']
    return render_template('admin_settings.html', settings=data, logo_url=logo_url, banner_url=banner_url, overlay_url=overlay_url)


if __name__ == '__main__':
    # Enable debug for development
    app.run(debug=True, host='0.0.0.0', port=5000)
