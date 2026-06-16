import os
import sqlite3
from flask import Flask, render_template_string, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user

app = Flask(__name__)
app.secret_key = os.urandom(24)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

def get_db():
    conn = sqlite3.connect('/tmp/database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, balance REAL DEFAULT 0.0, is_admin INTEGER DEFAULT 0)')
    cursor.execute('CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, type TEXT, amount REAL, status TEXT DEFAULT "Pending")')
    try:
        cursor.execute("INSERT INTO users (username, password, is_admin) VALUES ('admin', 'admin123', 1)")
        cursor.execute("INSERT INTO users (username, password, balance, is_admin) VALUES ('user1', 'user123', 5000.0, 0)")
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    conn.close()

class User(UserMixin):
    def __init__(self, id, username, is_admin):
        self.id = id
        self.username = username
        self.is_admin = is_admin

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    conn.close()
    if user:
        return User(user['id'], user['username'], user['is_admin'])
    return None

BASE_CSS = '<style>body{font-family:sans-serif; background:#0f172a; color:#fff; padding:15px;} .card{background:#1e293b; padding:20px; border-radius:10px; margin-bottom:15px;} .btn{display:block; width:100%; padding:12px; border:none; border-radius:6px; font-weight:bold; text-align:center; text-decoration:none; margin:10px 0; color:white;} .btn-green{background:#10b981;} .btn-blue{background:#3b82f6;} input{width:100%; padding:12px; margin:8px 0; background:#334155; color:white; border:none; border-radius:6px; box-sizing:border-box;}</style>'

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password)).fetchone()
        conn.close()
        if user:
            user_obj = User(user['id'], user['username'], user['is_admin'])
            login_user(user_obj)
            if user['is_admin']:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('user_dashboard'))
    return render_template_string(f'<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">{BASE_CSS}</head><body><h2>Sign In</h2><div class="card"><form method="POST"><input type="text" name="username" placeholder="Username" required><input type="password" name="password" placeholder="Password" required><button type="submit" class="btn btn-green">Login</button></form><p style="font-size:12px; color:#94a3b8;">Admin: admin / admin123<br>User: user1 / user123</p></div></body></html>')

@app.route('/dashboard')
@login_required
def user_dashboard():
    conn = get_db()
    user_data = conn.execute('SELECT balance FROM users WHERE id = ?', (current_user.id,)).fetchone()
    tx_history = conn.execute('SELECT * FROM transactions WHERE username = ? ORDER BY id DESC', (current_user.username,)).fetchall()
    conn.close()
    return render_template_string(f'<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">{BASE_CSS}</head><body><div class="card" style="text-align:center;"><h3>Balance</h3><h1>{user_data["balance"]}</h1></div><div style="display:flex; gap:10px;"><a href="{url_for("deposit")}" class="btn btn-green" style="flex:1;">Deposit</a><a href="{url_for("withdraw")}" class="btn btn-blue" style="flex:1;">Withdraw</a></div><br><a href="{url_for("logout")}" style="color:#ef4444;">Logout</a></body></html>')

@app.route('/deposit', methods=['GET', 'POST'])
@login_required
def deposit():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        conn = get_db()
        conn.execute('INSERT INTO transactions (username, type, amount, status) VALUES (?, "deposit", ?, "Pending")', (current_user.username, amount))
        conn.commit()
        conn.close()
        return redirect(url_for('user_dashboard'))
    return render_template_string(f'<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">{BASE_CSS}</head><body><h2>Deposit</h2><div class="card"><form method="POST"><input type="number" name="amount" placeholder="Amount" required><button type="submit" class="btn btn-green">Submit</button></form></div></body></html>')

@app.route('/withdraw', methods=['GET', 'POST'])
@login_required
def withdraw():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        conn = get_db()
        conn.execute('INSERT INTO transactions (username, type, amount, status) VALUES (?, "withdrawal", ?, "Pending")', (current_user.username, amount))
        conn.commit()
        conn.close()
        return redirect(url_for('user_dashboard'))
    return render_template_string(f'<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">{BASE_CSS}</head><body><h2>Withdraw</h2><div class="card"><form method="POST"><input type="number" name="amount" placeholder="Amount" required><button type="submit" class="btn btn-blue">Submit</button></form></div></body></html>')

@app.route('/admin')
@login_required
def admin_dashboard():
    conn = get_db()
    pending_tx = conn.execute('SELECT * FROM transactions WHERE status = "Pending"').fetchall()
    conn.close()
    html_string = f'<html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">{BASE_CSS}</head><body><h2>Admin Panel</h2>'
    for tx in pending_tx:
        html_string += f'<div class="card"><p>User: {tx["username"]}</p><p>Type: {tx["type"]}</p><p>Amount: {tx["amount"]}</p><a href="/admin/approve/{tx["id"]}" class="btn btn-green">Approve</a></div>'
    html_string += f'<br><a href="{url_for("logout")}" style="color:#ef4444;">Logout</a></body></html>'
    return html_string

@app.route('/admin/approve/<int:tx_id>')
@login_required
def approve_transaction(tx_id):
    conn = get_db()
    tx = conn.execute('SELECT * FROM transactions WHERE id = ?', (tx_id,)).fetchone()
    if tx:
        if tx['type'] == 'deposit':
            conn.execute('UPDATE users SET balance = balance + ? WHERE username = ?', (tx['amount'], tx['username']))
        elif tx['type'] == 'withdrawal':
            conn.execute('UPDATE users SET balance = balance - ? WHERE username = ?', (tx['amount'], tx['username']))
        conn.execute('UPDATE transactions SET status = "Approved" WHERE id = ?', (tx_id,))
        conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
