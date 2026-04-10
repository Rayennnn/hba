"""
HBA Academy - Backend Server
Python HTTP Server + SQLite + Admin Auth
No external dependencies required.
"""

import http.server
import json
import sqlite3
import hashlib
import secrets
import os
import urllib.parse
from datetime import datetime, timedelta
import mimetypes

PORT = 3000
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.sqlite')

# Admin credentials
ADMIN_EMAIL = 'admin@hba-academy.com'
ADMIN_PASSWORD = 'hba2026admin'

# Session storage (in-memory)
sessions = {}
client_sessions = {}

# Formation name mapping
FORMATION_NAMES = {
    'developpement-web': 'Développement Web Full-Stack',
    'cloud-computing': 'Cloud Computing & DevOps',
    'data-analytics': 'Data Analytics Professionnel',
    'ia-machine-learning': 'IA & Machine Learning',
    'marketing-digital': 'Marketing Digital Mastery',
    'ui-ux-design': 'UI/UX Design Essentials',
    'python-debutants': 'Python pour Débutants',
    'frontend-development': 'Front-End Development',
    'gestion-projet': 'Gestion de Projet Professionnel',
}


def hash_password(password):
    salt = 'hba-academy-salt-2026'
    return hashlib.sha256((salt + password).encode()).hexdigest()


def init_database():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS inscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        email TEXT NOT NULL,
        telephone TEXT NOT NULL,
        ville TEXT DEFAULT '',
        formation TEXT NOT NULL,
        mode TEXT DEFAULT 'presentiel',
        message TEXT DEFAULT '',
        statut TEXT DEFAULT 'Nouveau',
        date_inscription DATETIME DEFAULT CURRENT_TIMESTAMP,
        client_id INTEGER DEFAULT NULL
    )''')

    # Add client_id column if missing (migration for existing DBs)
    try:
        c.execute('ALTER TABLE inscriptions ADD COLUMN client_id INTEGER DEFAULT NULL')
    except sqlite3.OperationalError:
        pass  # Column already exists

    c.execute('''CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        telephone TEXT NOT NULL,
        password TEXT NOT NULL,
        date_creation DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS admin_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        nom TEXT DEFAULT 'Administrateur'
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        email TEXT NOT NULL,
        telephone TEXT DEFAULT '',
        sujet TEXT NOT NULL,
        message TEXT NOT NULL,
        statut TEXT DEFAULT 'Nouveau',
        reponse TEXT DEFAULT '',
        date_envoi DATETIME DEFAULT CURRENT_TIMESTAMP,
        date_reponse DATETIME DEFAULT NULL
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS analytics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        visitor_id TEXT NOT NULL,
        page_path TEXT NOT NULL,
        region TEXT DEFAULT 'Inconnue',
        duration INTEGER DEFAULT 0,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')

    # Seed admin user
    c.execute('SELECT id FROM admin_users WHERE email = ?', (ADMIN_EMAIL,))
    if not c.fetchone():
        c.execute('INSERT INTO admin_users (email, password, nom) VALUES (?, ?, ?)',
                  (ADMIN_EMAIL, hash_password(ADMIN_PASSWORD), 'Admin HBA'))
        print(f'✅ Admin user created: {ADMIN_EMAIL}')

    conn.commit()
    conn.close()


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def dict_from_row(row):
    if row is None:
        return None
    return dict(row)


def parse_cookies(cookie_header):
    if not cookie_header:
        return {}
    cookies = {}
    for item in cookie_header.split(';'):
        item = item.strip()
        if '=' in item:
            key, val = item.split('=', 1)
            cookies[key.strip()] = val.strip()
    return cookies


def get_session(cookie_header):
    cookies = parse_cookies(cookie_header)
    session_id = cookies.get('session_id')
    if session_id and session_id in sessions:
        return sessions[session_id]
    return None


def get_client_session(cookie_header):
    cookies = parse_cookies(cookie_header)
    session_id = cookies.get('client_session_id')
    if session_id and session_id in client_sessions:
        return client_sessions[session_id]
    return None


class HBAHandler(http.server.BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        # Cleaner log
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {args[0]}")

    def get_cors_origin(self):
        origin = self.headers.get('Origin')
        return origin if origin else '*'

    def send_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', self.get_cors_origin())
        self.send_header('Access-Control-Allow-Credentials', 'true')

    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_cors_headers()
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def read_json_body(self):
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length)
        return json.loads(body.decode('utf-8')) if body else {}

    def require_admin(self):
        session = get_session(self.headers.get('Cookie'))
        if not session:
            self.send_json({'error': 'Non autorisé. Veuillez vous connecter.'}, 401)
            return None
        return session

    def serve_static(self, file_path):
        """Serve a static file."""
        full_path = os.path.join(BASE_DIR, file_path)
        full_path = os.path.normpath(full_path)

        # Security: prevent directory traversal
        if not full_path.startswith(os.path.normpath(BASE_DIR)):
            self.send_error(403)
            return

        if os.path.isdir(full_path):
            full_path = os.path.join(full_path, 'index.html')

        if not os.path.exists(full_path):
            self.send_error(404)
            return

        mime_type, _ = mimetypes.guess_type(full_path)
        if mime_type is None:
            mime_type = 'application/octet-stream'

        try:
            with open(full_path, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', mime_type)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception:
            self.send_error(500)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_cors_headers()
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PATCH, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # API Routes
        if path == '/api/admin/me':
            session = get_session(self.headers.get('Cookie'))
            if session:
                self.send_json({'authenticated': True, 'admin': {'email': session['email'], 'nom': session['nom']}})
            else:
                self.send_json({'authenticated': False}, 401)
            return

        if path == '/api/clients/me':
            client = get_client_session(self.headers.get('Cookie'))
            if client:
                self.send_json({'authenticated': True, 'client': client})
            else:
                self.send_json({'authenticated': False}, 401)
            return

        if path == '/api/clients/inscriptions':
            client = get_client_session(self.headers.get('Cookie'))
            if not client:
                self.send_json({'error': 'Non autorisé.'}, 401)
                return
            try:
                conn = get_db()
                c = conn.cursor()
                c.execute('SELECT * FROM inscriptions WHERE client_id = ? ORDER BY date_inscription DESC', (client['id'],))
                inscriptions = [dict_from_row(row) for row in c.fetchall()]
                for i in inscriptions:
                    i['formation_label'] = FORMATION_NAMES.get(i['formation'], i['formation'])
                conn.close()
                self.send_json(inscriptions)
            except Exception as e:
                print(f'Client inscriptions error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/inscriptions':
            session = self.require_admin()
            if not session:
                return
            try:
                conn = get_db()
                c = conn.cursor()
                sql = 'SELECT * FROM inscriptions WHERE 1=1'
                params = []

                search = query.get('search', [None])[0]
                if search:
                    sql += ' AND (nom LIKE ? OR prenom LIKE ? OR email LIKE ? OR telephone LIKE ?)'
                    s = f'%{search}%'
                    params.extend([s, s, s, s])

                formation = query.get('formation', [None])[0]
                if formation:
                    sql += ' AND formation = ?'
                    params.append(formation)

                statut = query.get('statut', [None])[0]
                if statut:
                    sql += ' AND statut = ?'
                    params.append(statut)

                sql += ' ORDER BY date_inscription DESC'
                c.execute(sql, params)

                inscriptions = [dict_from_row(row) for row in c.fetchall()]
                for i in inscriptions:
                    i['formation_label'] = FORMATION_NAMES.get(i['formation'], i['formation'])

                conn.close()
                self.send_json(inscriptions)
            except Exception as e:
                print(f'Error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/admin/stats':
            session = self.require_admin()
            if not session:
                return
            try:
                conn = get_db()
                c = conn.cursor()

                total = c.execute('SELECT COUNT(*) FROM inscriptions').fetchone()[0]
                nouveau = c.execute("SELECT COUNT(*) FROM inscriptions WHERE statut = 'Nouveau'").fetchone()[0]
                contacte = c.execute("SELECT COUNT(*) FROM inscriptions WHERE statut = 'Contacté'").fetchone()[0]
                confirme = c.execute("SELECT COUNT(*) FROM inscriptions WHERE statut = 'Confirmé'").fetchone()[0]
                annule = c.execute("SELECT COUNT(*) FROM inscriptions WHERE statut = 'Annulé'").fetchone()[0]
                today = c.execute("SELECT COUNT(*) FROM inscriptions WHERE date(date_inscription) = date('now')").fetchone()[0]
                this_week = c.execute("SELECT COUNT(*) FROM inscriptions WHERE date_inscription >= date('now', '-7 days')").fetchone()[0]

                c.execute('SELECT formation, COUNT(*) as count FROM inscriptions GROUP BY formation ORDER BY count DESC')
                by_formation = [{'formation': r['formation'], 'count': r['count'],
                                 'label': FORMATION_NAMES.get(r['formation'], r['formation'])}
                                for r in c.fetchall()]

                c.execute('SELECT * FROM inscriptions ORDER BY date_inscription DESC LIMIT 5')
                recent = [dict_from_row(r) for r in c.fetchall()]
                for r in recent:
                    r['formation_label'] = FORMATION_NAMES.get(r['formation'], r['formation'])

                # Messages stats
                msg_total = c.execute('SELECT COUNT(*) FROM messages').fetchone()[0]
                msg_nouveau = c.execute("SELECT COUNT(*) FROM messages WHERE statut = 'Nouveau'").fetchone()[0]

                conn.close()
                self.send_json({
                    'total': total, 'nouveau': nouveau, 'contacte': contacte,
                    'confirme': confirme, 'annule': annule, 'today': today,
                    'thisWeek': this_week, 'byFormation': by_formation, 'recent': recent,
                    'messagesTotal': msg_total, 'messagesNouveau': msg_nouveau
                })
            except Exception as e:
                print(f'Stats error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        # ===== MESSAGES API (admin) =====
        if path == '/api/messages':
            session = self.require_admin()
            if not session:
                return
            try:
                conn = get_db()
                c = conn.cursor()
                sql = 'SELECT * FROM messages WHERE 1=1'
                params = []

                search = query.get('search', [None])[0]
                if search:
                    sql += ' AND (nom LIKE ? OR email LIKE ? OR sujet LIKE ?)'
                    s = f'%{search}%'
                    params.extend([s, s, s])

                statut = query.get('statut', [None])[0]
                if statut:
                    sql += ' AND statut = ?'
                    params.append(statut)

                sql += ' ORDER BY date_envoi DESC'
                c.execute(sql, params)
                messages = [dict_from_row(row) for row in c.fetchall()]
                conn.close()
                self.send_json(messages)
            except Exception as e:
                print(f'Messages error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/messages/stats':
            session = self.require_admin()
            if not session:
                return
            try:
                conn = get_db()
                c = conn.cursor()
                total = c.execute('SELECT COUNT(*) FROM messages').fetchone()[0]
                nouveau = c.execute("SELECT COUNT(*) FROM messages WHERE statut = 'Nouveau'").fetchone()[0]
                lu = c.execute("SELECT COUNT(*) FROM messages WHERE statut = 'Lu'").fetchone()[0]
                repondu = c.execute("SELECT COUNT(*) FROM messages WHERE statut = 'Répondu'").fetchone()[0]
                today = c.execute("SELECT COUNT(*) FROM messages WHERE date(date_envoi) = date('now')").fetchone()[0]
                conn.close()
                self.send_json({'total': total, 'nouveau': nouveau, 'lu': lu, 'repondu': repondu, 'today': today})
            except Exception as e:
                print(f'Message stats error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/admin/analytics':
            session = self.require_admin()
            if not session:
                return
            try:
                days_param = query.get('days', ['30'])[0]
                try:
                    days = int(days_param)
                except ValueError:
                    days = 30

                conn = get_db()
                c = conn.cursor()
                
                # --- Traffic KPIs ---
                total_visitors = c.execute('SELECT COUNT(DISTINCT visitor_id) FROM analytics').fetchone()[0] or 0
                total_pageviews = c.execute('SELECT COUNT(*) FROM analytics').fetchone()[0] or 0
                total_sessions = c.execute('SELECT COUNT(DISTINCT session_id) FROM analytics').fetchone()[0] or 1
                avg_views = round(total_pageviews / total_sessions, 2) if total_sessions > 0 else 0
                
                total_dur = c.execute('SELECT SUM(duration) FROM analytics').fetchone()[0] or 0
                avg_dur = round(total_dur / total_sessions) if total_sessions > 0 else 0

                # Bounce rate (sessions with only 1 pageview)
                c.execute('SELECT session_id, COUNT(*) as pv FROM analytics GROUP BY session_id')
                session_rows = c.fetchall()
                bounce_count = sum(1 for s in session_rows if s['pv'] == 1)
                bounce_rate = round((bounce_count / len(session_rows)) * 100, 1) if session_rows else 0
                
                # --- Regions ---
                c.execute('SELECT region, COUNT(DISTINCT visitor_id) as count FROM analytics GROUP BY region ORDER BY count DESC LIMIT 6')
                regions = [{'region': r['region'], 'count': r['count']} for r in c.fetchall()]
                
                # --- Traffic time series (configurable days) ---
                c.execute(f'''
                    SELECT date(timestamp) as d, 
                           COUNT(DISTINCT visitor_id) as visitors,
                           COUNT(*) as pageviews
                    FROM analytics 
                    WHERE timestamp >= date('now', '-{days} days')
                    GROUP BY d
                    ORDER BY d ASC
                ''')
                time_series = [{'date': r['d'], 'visitors': r['visitors'], 'pageviews': r['pageviews']} for r in c.fetchall()]
                
                # --- Top pages ---
                c.execute('SELECT page_path, COUNT(*) as views, COUNT(DISTINCT visitor_id) as unique_visitors FROM analytics GROUP BY page_path ORDER BY views DESC LIMIT 10')
                top_pages = [{'page': r['page_path'], 'views': r['views'], 'unique': r['unique_visitors']} for r in c.fetchall()]
                
                # --- Inscription KPIs ---
                total_inscriptions = c.execute('SELECT COUNT(*) FROM inscriptions').fetchone()[0] or 0
                inscriptions_today = c.execute("SELECT COUNT(*) FROM inscriptions WHERE date(date_inscription) = date('now')").fetchone()[0] or 0
                inscriptions_week = c.execute("SELECT COUNT(*) FROM inscriptions WHERE date_inscription >= date('now', '-7 days')").fetchone()[0] or 0
                inscriptions_month = c.execute("SELECT COUNT(*) FROM inscriptions WHERE date_inscription >= date('now', '-30 days')").fetchone()[0] or 0

                # --- Inscription status breakdown ---
                c.execute("SELECT statut, COUNT(*) as count FROM inscriptions GROUP BY statut")
                status_breakdown = [{'status': r['statut'], 'count': r['count']} for r in c.fetchall()]

                # --- Inscriptions by formation ---
                c.execute("SELECT formation, COUNT(*) as count FROM inscriptions GROUP BY formation ORDER BY count DESC")
                formation_dist = [{'formation': r['formation'], 'label': FORMATION_NAMES.get(r['formation'], r['formation']), 'count': r['count']} for r in c.fetchall()]

                # --- Inscriptions by mode ---
                c.execute("SELECT mode, COUNT(*) as count FROM inscriptions GROUP BY mode ORDER BY count DESC")
                mode_dist = [{'mode': r['mode'], 'count': r['count']} for r in c.fetchall()]

                # --- Inscriptions trend (last 6 months) ---
                c.execute('''
                    SELECT strftime('%Y-%m', date_inscription) as month, COUNT(*) as count
                    FROM inscriptions
                    WHERE date_inscription >= date('now', '-6 months')
                    GROUP BY month
                    ORDER BY month ASC
                ''')
                inscription_trend = [{'month': r['month'], 'count': r['count']} for r in c.fetchall()]

                # --- Inscriptions by city ---
                c.execute("SELECT ville, COUNT(*) as count FROM inscriptions WHERE ville != '' GROUP BY ville ORDER BY count DESC LIMIT 8")
                city_dist = [{'city': r['ville'], 'count': r['count']} for r in c.fetchall()]

                # --- Messages KPIs ---
                total_messages = c.execute('SELECT COUNT(*) FROM messages').fetchone()[0] or 0
                msg_nouveau = c.execute("SELECT COUNT(*) FROM messages WHERE statut = 'Nouveau'").fetchone()[0] or 0
                msg_repondu = c.execute("SELECT COUNT(*) FROM messages WHERE statut = 'Répondu'").fetchone()[0] or 0
                msg_response_rate = round((msg_repondu / total_messages) * 100, 1) if total_messages > 0 else 0

                # --- Messages trend (last 6 months) ---
                c.execute('''
                    SELECT strftime('%Y-%m', date_envoi) as month, COUNT(*) as count
                    FROM messages
                    WHERE date_envoi >= date('now', '-6 months')
                    GROUP BY month
                    ORDER BY month ASC
                ''')
                message_trend = [{'month': r['month'], 'count': r['count']} for r in c.fetchall()]

                # --- Conversion rate (Confirmé / Total) ---
                confirme_count = c.execute("SELECT COUNT(*) FROM inscriptions WHERE statut = 'Confirmé'").fetchone()[0] or 0
                conversion_rate = round((confirme_count / total_inscriptions) * 100, 1) if total_inscriptions > 0 else 0

                # --- Clients total ---
                total_clients = c.execute('SELECT COUNT(*) FROM clients').fetchone()[0] or 0

                conn.close()
                self.send_json({
                    'kpis': {
                        'visitors': total_visitors,
                        'pageviews': total_pageviews,
                        'avg_views': avg_views,
                        'avg_duration': avg_dur,
                        'bounce_rate': bounce_rate,
                        'total_sessions': len(session_rows) if session_rows else 0
                    },
                    'regions': regions,
                    'timeSeries': time_series,
                    'topPages': top_pages,
                    'inscriptions': {
                        'total': total_inscriptions,
                        'today': inscriptions_today,
                        'week': inscriptions_week,
                        'month': inscriptions_month,
                        'statusBreakdown': status_breakdown,
                        'byFormation': formation_dist,
                        'byMode': mode_dist,
                        'trend': inscription_trend,
                        'byCity': city_dist,
                        'conversionRate': conversion_rate
                    },
                    'messages': {
                        'total': total_messages,
                        'nouveau': msg_nouveau,
                        'repondu': msg_repondu,
                        'responseRate': msg_response_rate,
                        'trend': message_trend
                    },
                    'clients': {
                        'total': total_clients
                    }
                })
            except Exception as e:
                print(f'Analytics GET error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        # Static files
        file_path = path.lstrip('/')
        if not file_path:
            file_path = 'index.html'
        self.serve_static(file_path)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path

        if path == '/api/track':
            try:
                data = self.read_json_body()
                session_id = data.get('session_id', '')
                visitor_id = data.get('visitor_id', '')
                page_path = data.get('page_path', '')
                region = data.get('region', 'Inconnue')
                duration = int(data.get('duration', 0))
                
                if not all([session_id, visitor_id, page_path]):
                    self.send_json({'error': 'Données invalides'}, 400)
                    return
                
                conn = get_db()
                c = conn.cursor()
                
                # Try to find latest entry for this page within the same session
                c.execute('''
                    SELECT id, duration FROM analytics 
                    WHERE session_id = ? AND page_path = ? 
                    ORDER BY timestamp DESC LIMIT 1
                ''', (session_id, page_path))
                row = c.fetchone()
                
                if row and duration > row['duration']:
                    # Update duration if greater
                    c.execute('UPDATE analytics SET duration = ?, region = ? WHERE id = ?', (duration, region, row['id']))
                elif not row:
                    # Insert new pageview
                    c.execute('''INSERT INTO analytics (session_id, visitor_id, page_path, region, duration)
                                 VALUES (?, ?, ?, ?, ?)''', (session_id, visitor_id, page_path, region, duration))
                
                conn.commit()
                conn.close()
                self.send_json({'success': True})
            except Exception as e:
                print(f'Analytics POST error: {e}')
                self.send_json({'error': 'Erreur serveur'}, 500)
            return

        # ===== PUBLIC: Submit contact message =====
        if path == '/api/messages':
            try:
                data = self.read_json_body()
                nom = data.get('nom', '').strip()
                email = data.get('email', '').strip()
                telephone = data.get('telephone', '').strip()
                sujet = data.get('sujet', '').strip()
                message = data.get('message', '').strip()

                if not all([nom, email, sujet, message]):
                    self.send_json({'error': 'Veuillez remplir tous les champs obligatoires.'}, 400)
                    return

                conn = get_db()
                c = conn.cursor()
                c.execute('''INSERT INTO messages (nom, email, telephone, sujet, message)
                             VALUES (?, ?, ?, ?, ?)''',
                          (nom, email, telephone, sujet, message))
                conn.commit()
                last_id = c.lastrowid
                conn.close()

                self.send_json({'success': True, 'message': 'Votre message a été envoyé avec succès.', 'id': last_id}, 201)
            except Exception as e:
                print(f'Message submit error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        # ===== ADMIN: Reply to message =====
        if path.startswith('/api/messages/') and path.endswith('/reply'):
            session = self.require_admin()
            if not session:
                return
            try:
                parts = path.strip('/').split('/')
                message_id = int(parts[2])
                data = self.read_json_body()
                reponse = data.get('reponse', '').strip()

                if not reponse:
                    self.send_json({'error': 'La réponse ne peut pas être vide.'}, 400)
                    return

                conn = get_db()
                c = conn.cursor()
                c.execute("UPDATE messages SET reponse = ?, statut = 'Répondu', date_reponse = CURRENT_TIMESTAMP WHERE id = ?",
                          (reponse, message_id))
                conn.commit()
                changes = c.rowcount
                conn.close()

                if changes == 0:
                    self.send_json({'error': 'Message non trouvé.'}, 404)
                    return

                self.send_json({'success': True, 'message': 'Réponse envoyée avec succès.'})
            except Exception as e:
                print(f'Reply error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/inscriptions':
            try:
                data = self.read_json_body()
                nom = data.get('nom', '').strip()
                prenom = data.get('prenom', '').strip()
                email = data.get('email', '').strip()
                telephone = data.get('telephone', '').strip()
                formation = data.get('formation', '').strip()

                if not all([nom, prenom, email, telephone, formation]):
                    self.send_json({'error': 'Champs obligatoires manquants.'}, 400)
                    return

                # Link to client if logged in
                client = get_client_session(self.headers.get('Cookie'))
                client_id = client['id'] if client else None

                conn = get_db()
                c = conn.cursor()
                c.execute('''INSERT INTO inscriptions (nom, prenom, email, telephone, ville, formation, mode, message, client_id)
                             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                          (nom, prenom, email, telephone,
                           data.get('ville', ''), formation,
                           data.get('mode', 'presentiel'), data.get('message', ''), client_id))
                conn.commit()
                last_id = c.lastrowid
                conn.close()

                self.send_json({'success': True, 'message': 'Inscription enregistrée avec succès.', 'id': last_id}, 201)
            except Exception as e:
                print(f'Inscription error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/admin/login':
            try:
                data = self.read_json_body()
                email = data.get('email', '').strip()
                password = data.get('password', '').strip()

                if not email or not password:
                    self.send_json({'error': 'Email et mot de passe requis.'}, 400)
                    return

                conn = get_db()
                c = conn.cursor()
                c.execute('SELECT * FROM admin_users WHERE email = ?', (email,))
                admin = dict_from_row(c.fetchone())
                conn.close()

                if not admin or admin['password'] != hash_password(password):
                    self.send_json({'error': 'Email ou mot de passe incorrect.'}, 401)
                    return

                session_id = secrets.token_hex(32)
                sessions[session_id] = {'id': admin['id'], 'email': admin['email'], 'nom': admin['nom']}

                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Set-Cookie', f'session_id={session_id}; Path=/; HttpOnly; Max-Age=86400')
                self.send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': True, 'message': 'Connexion réussie.',
                    'admin': {'email': admin['email'], 'nom': admin['nom']}
                }, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                print(f'Login error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/admin/logout':
            cookie = self.headers.get('Cookie', '')
            for item in cookie.split(';'):
                item = item.strip()
                if item.startswith('session_id='):
                    sid = item.split('=', 1)[1]
                    sessions.pop(sid, None)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Set-Cookie', 'session_id=; Path=/; Max-Age=0')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'message': 'Déconnexion réussie.'}).encode('utf-8'))
            return

        # ===== CLIENT AUTH =====
        if path == '/api/clients/register':
            try:
                data = self.read_json_body()
                nom = data.get('nom', '').strip()
                prenom = data.get('prenom', '').strip()
                email = data.get('email', '').strip()
                telephone = data.get('telephone', '').strip()
                password = data.get('password', '').strip()

                if not all([nom, prenom, email, telephone, password]):
                    self.send_json({'error': 'Tous les champs sont obligatoires.'}, 400)
                    return

                if len(password) < 6:
                    self.send_json({'error': 'Le mot de passe doit contenir au moins 6 caractères.'}, 400)
                    return

                conn = get_db()
                c = conn.cursor()
                # Check if email exists
                c.execute('SELECT id FROM clients WHERE email = ?', (email,))
                if c.fetchone():
                    conn.close()
                    self.send_json({'error': 'Un compte existe déjà avec cet email.'}, 409)
                    return

                c.execute('INSERT INTO clients (nom, prenom, email, telephone, password) VALUES (?, ?, ?, ?, ?)',
                          (nom, prenom, email, telephone, hash_password(password)))
                conn.commit()
                client_id = c.lastrowid
                conn.close()

                # Auto-login after registration
                session_id = secrets.token_hex(32)
                client_sessions[session_id] = {'id': client_id, 'email': email, 'nom': nom, 'prenom': prenom}

                self.send_response(201)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Set-Cookie', f'client_session_id={session_id}; Path=/; HttpOnly; Max-Age=86400')
                self.send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': True, 'message': 'Compte créé avec succès.',
                    'client': {'id': client_id, 'email': email, 'nom': nom, 'prenom': prenom}
                }, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                print(f'Register error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/clients/login':
            try:
                data = self.read_json_body()
                email = data.get('email', '').strip()
                password = data.get('password', '').strip()

                if not email or not password:
                    self.send_json({'error': 'Email et mot de passe requis.'}, 400)
                    return

                # Try admin login first
                conn = get_db()
                c = conn.cursor()
                c.execute('SELECT * FROM admin_users WHERE email = ?', (email,))
                admin = dict_from_row(c.fetchone())
                if admin and admin['password'] == hash_password(password):
                    conn.close()
                    session_id = secrets.token_hex(32)
                    sessions[session_id] = {'id': admin['id'], 'email': admin['email'], 'nom': admin['nom']}
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self.send_header('Set-Cookie', f'session_id={session_id}; Path=/; HttpOnly; Max-Age=86400')
                    self.send_cors_headers()
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        'success': True, 'role': 'admin', 'redirect': '/admin/dashboard.html',
                        'message': 'Connexion admin réussie.'
                    }, ensure_ascii=False).encode('utf-8'))
                    return

                # Try client login
                c.execute('SELECT * FROM clients WHERE email = ?', (email,))
                client = dict_from_row(c.fetchone())
                conn.close()

                if not client or client['password'] != hash_password(password):
                    self.send_json({'error': 'Email ou mot de passe incorrect.'}, 401)
                    return

                session_id = secrets.token_hex(32)
                client_sessions[session_id] = {
                    'id': client['id'], 'email': client['email'],
                    'nom': client['nom'], 'prenom': client['prenom']
                }

                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Set-Cookie', f'client_session_id={session_id}; Path=/; HttpOnly; Max-Age=86400')
                self.send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': True, 'role': 'client', 'redirect': '/mon-espace.html',
                    'message': 'Connexion réussie.',
                    'client': {'email': client['email'], 'nom': client['nom'], 'prenom': client['prenom']}
                }, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                print(f'Client login error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        if path == '/api/clients/logout':
            cookies = parse_cookies(self.headers.get('Cookie', ''))
            sid = cookies.get('client_session_id')
            if sid:
                client_sessions.pop(sid, None)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Set-Cookie', 'client_session_id=; Path=/; Max-Age=0')
            self.end_headers()
            self.wfile.write(json.dumps({'success': True, 'message': 'Déconnexion réussie.'}).encode('utf-8'))
            return

        self.send_json({'error': 'Route non trouvée.'}, 404)

    def do_PATCH(self):
        path = urllib.parse.urlparse(self.path).path
        parts = path.strip('/').split('/')

        # PATCH /api/inscriptions/:id/status
        if len(parts) == 4 and parts[0] == 'api' and parts[1] == 'inscriptions' and parts[3] == 'status':
            session = self.require_admin()
            if not session:
                return

            try:
                inscription_id = int(parts[2])
                data = self.read_json_body()
                statut = data.get('statut', '')
                valid = ['Nouveau', 'Contacté', 'Confirmé', 'Annulé']
                if statut not in valid:
                    self.send_json({'error': 'Statut invalide.'}, 400)
                    return

                conn = get_db()
                c = conn.cursor()
                c.execute('UPDATE inscriptions SET statut = ? WHERE id = ?', (statut, inscription_id))
                conn.commit()
                changes = c.rowcount
                conn.close()

                if changes == 0:
                    self.send_json({'error': 'Inscription non trouvée.'}, 404)
                    return

                self.send_json({'success': True, 'message': 'Statut mis à jour.'})
            except Exception as e:
                print(f'Update error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        # PATCH /api/messages/:id/status
        if len(parts) == 4 and parts[0] == 'api' and parts[1] == 'messages' and parts[3] == 'status':
            session = self.require_admin()
            if not session:
                return
            try:
                message_id = int(parts[2])
                data = self.read_json_body()
                statut = data.get('statut', '')
                valid = ['Nouveau', 'Lu', 'Répondu']
                if statut not in valid:
                    self.send_json({'error': 'Statut invalide.'}, 400)
                    return

                conn = get_db()
                c = conn.cursor()
                c.execute('UPDATE messages SET statut = ? WHERE id = ?', (statut, message_id))
                conn.commit()
                changes = c.rowcount
                conn.close()

                if changes == 0:
                    self.send_json({'error': 'Message non trouvé.'}, 404)
                    return

                self.send_json({'success': True, 'message': 'Statut mis à jour.'})
            except Exception as e:
                print(f'Message status error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        self.send_json({'error': 'Route non trouvée.'}, 404)

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        parts = path.strip('/').split('/')

        # DELETE /api/inscriptions/:id
        if len(parts) == 3 and parts[0] == 'api' and parts[1] == 'inscriptions':
            session = self.require_admin()
            if not session:
                return

            try:
                inscription_id = int(parts[2])
                conn = get_db()
                c = conn.cursor()
                c.execute('DELETE FROM inscriptions WHERE id = ?', (inscription_id,))
                conn.commit()
                changes = c.rowcount
                conn.close()

                if changes == 0:
                    self.send_json({'error': 'Inscription non trouvée.'}, 404)
                    return

                self.send_json({'success': True, 'message': 'Inscription supprimée.'})
            except Exception as e:
                print(f'Delete error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        # DELETE /api/messages/:id
        if len(parts) == 3 and parts[0] == 'api' and parts[1] == 'messages':
            session = self.require_admin()
            if not session:
                return
            try:
                message_id = int(parts[2])
                conn = get_db()
                c = conn.cursor()
                c.execute('DELETE FROM messages WHERE id = ?', (message_id,))
                conn.commit()
                changes = c.rowcount
                conn.close()

                if changes == 0:
                    self.send_json({'error': 'Message non trouvé.'}, 404)
                    return

                self.send_json({'success': True, 'message': 'Message supprimé.'})
            except Exception as e:
                print(f'Delete message error: {e}')
                self.send_json({'error': 'Erreur serveur.'}, 500)
            return

        self.send_json({'error': 'Route non trouvée.'}, 404)


if __name__ == '__main__':
    init_database()
    server = http.server.ThreadingHTTPServer(('', PORT), HBAHandler)
    print(f'\n🚀 HBA Academy Server running at http://localhost:{PORT}')
    print(f'📊 Admin Dashboard: http://localhost:{PORT}/admin/login.html')
    print(f'🔐 Connexion: http://localhost:{PORT}/connexion.html')
    print(f'📝 Inscription Form: http://localhost:{PORT}/inscription.html')
    print(f'📧 Contact: http://localhost:{PORT}/contact.html\n')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n🛑 Server stopped.')
        server.server_close()
