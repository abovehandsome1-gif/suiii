from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
import os
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'boame_secret_key_change_in_production'

# Database Configuration
# In production (Render), we will use DATABASE_URL (PostgreSQL)
# Locally, we will fall back to sqlite
database_url = os.environ.get('DATABASE_URL')
if database_url:
    # SQLAlchemy 1.4+ requires postgresql:// instead of postgres://
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'database.db')

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Models
class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    icon = db.Column(db.String(10), nullable=False, default='📄')
    desc = db.Column(db.Text, nullable=False)
    price = db.Column(db.String(50), nullable=False)
    badge = db.Column(db.String(50), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'icon': self.icon,
            'desc': self.desc,
            'price': self.price,
            'badge': self.badge
        }

class Setting(db.Model):
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(255), nullable=False)

def get_setting(key, default):
    setting = Setting.query.get(key)
    return setting.value if setting else default

def set_setting(key, value):
    setting = Setting.query.get(key)
    if setting:
        setting.value = value
    else:
        setting = Setting(key=key, value=value)
        db.session.add(setting)
    db.session.commit()

# Ensure default password and data exists
with app.app_context():
    db.create_all()
    if not Setting.query.get('admin_pass'):
        # default: boame2025
        set_setting('admin_pass', generate_password_hash('boame2025'))
    
    if Service.query.count() == 0:
        default_services = [
            Service(name="Essay Writing", icon="✍️", desc="Academic essays across all disciplines. Properly structured, cited, and original.", price="From GH₵ 80", badge="Popular"),
            Service(name="Research Papers", icon="🔬", desc="In-depth research papers with full bibliography and methodology sections.", price="From GH₵ 150", badge=""),
            Service(name="Case Studies", icon="📊", desc="Business, law, or medical case studies with thorough analysis and recommendations.", price="From GH₵ 120", badge=""),
            Service(name="Dissertations", icon="🎓", desc="Full or partial dissertation writing including literature review and data analysis.", price="From GH₵ 500", badge="Premium"),
            Service(name="Math & Statistics", icon="📐", desc="Problem sets, statistical analysis, SPSS, and quantitative assignments.", price="From GH₵ 60", badge=""),
            Service(name="Online Exams", icon="💻", desc="We sit your online quizzes and exams on your behalf. Discreet and reliable.", price="From GH₵ 100", badge="Hot")
        ]
        db.session.bulk_save_objects(default_services)
        db.session.commit()


# --- PUBLIC ROUTES ---
@app.route('/')
def index():
    services = [s.to_dict() for s in Service.query.all()]
    wa_number = get_setting('boame_wa', '+233205039228')
    return render_template('index.html', services=services, wa_number=wa_number)


# --- ADMIN ROUTES ---
@app.route('/admin')
def admin():
    return render_template('admin.html', logged_in=session.get('admin_logged_in', False))


# --- API ROUTES ---
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    username = data.get('user')
    password = data.get('pass')
    
    if username == 'admin' and check_password_hash(get_setting('admin_pass', ''), password):
        session['admin_logged_in'] = True
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Invalid credentials"}), 401

@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.pop('admin_logged_in', None)
    return jsonify({"success": True})

@app.route('/api/password', methods=['POST'])
def api_password():
    if not session.get('admin_logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.json
    curr_pass = data.get('currPass')
    new_pass = data.get('newPass')
    
    if not check_password_hash(get_setting('admin_pass', ''), curr_pass):
        return jsonify({"success": False, "error": "Current password is wrong."})
        
    set_setting('admin_pass', generate_password_hash(new_pass))
    return jsonify({"success": True})

@app.route('/api/services', methods=['GET', 'POST'])
def api_services():
    if not session.get('admin_logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    if request.method == 'GET':
        services = [s.to_dict() for s in Service.query.all()]
        return jsonify(services)
        
    if request.method == 'POST':
        data = request.json
        s = Service(
            name=data.get('name'),
            icon=data.get('icon', '📄'),
            desc=data.get('desc'),
            price=data.get('price'),
            badge=data.get('badge', '')
        )
        db.session.add(s)
        db.session.commit()
        return jsonify(s.to_dict())

@app.route('/api/services/<int:service_id>', methods=['PUT', 'DELETE'])
def api_service_detail(service_id):
    if not session.get('admin_logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    s = Service.query.get_or_404(service_id)
    
    if request.method == 'PUT':
        data = request.json
        s.name = data.get('name', s.name)
        s.icon = data.get('icon', s.icon)
        s.desc = data.get('desc', s.desc)
        s.price = data.get('price', s.price)
        s.badge = data.get('badge', s.badge)
        db.session.commit()
        return jsonify(s.to_dict())
        
    if request.method == 'DELETE':
        db.session.delete(s)
        db.session.commit()
        return jsonify({"success": True})

@app.route('/api/settings', methods=['GET', 'POST'])
def api_settings():
    if not session.get('admin_logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    if request.method == 'GET':
        return jsonify({
            "wa_number": get_setting('boame_wa', '+233205039228')
        })
        
    if request.method == 'POST':
        data = request.json
        if 'wa_number' in data:
            set_setting('boame_wa', data['wa_number'])
        return jsonify({"success": True})

@app.route('/api/reset', methods=['POST'])
def api_reset():
    if not session.get('admin_logged_in'):
        return jsonify({"error": "Unauthorized"}), 401
        
    Service.query.delete()
    default_services = [
        Service(name="Essay Writing", icon="✍️", desc="Academic essays across all disciplines. Properly structured, cited, and original.", price="From GH₵ 80", badge="Popular"),
        Service(name="Research Papers", icon="🔬", desc="In-depth research papers with full bibliography and methodology sections.", price="From GH₵ 150", badge=""),
        Service(name="Case Studies", icon="📊", desc="Business, law, or medical case studies with thorough analysis and recommendations.", price="From GH₵ 120", badge=""),
        Service(name="Dissertations", icon="🎓", desc="Full or partial dissertation writing including literature review and data analysis.", price="From GH₵ 500", badge="Premium"),
        Service(name="Math & Statistics", icon="📐", desc="Problem sets, statistical analysis, SPSS, and quantitative assignments.", price="From GH₵ 60", badge=""),
        Service(name="Online Exams", icon="💻", desc="We sit your online quizzes and exams on your behalf. Discreet and reliable.", price="From GH₵ 100", badge="Hot")
    ]
    db.session.bulk_save_objects(default_services)
    db.session.commit()
    return jsonify({"success": True})

if __name__ == '__main__':
    app.run(debug=True)
