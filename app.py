from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from difflib import get_close_matches
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'qa.db')

app = Flask(__name__)
app.secret_key = 'replace-with-a-secure-random-key'  # change for production

ADMIN_USER = 'admin'
ADMIN_PASS = 'adminpass'  # change this in production

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS qa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

@app.before_first_request
def setup():
    init_db()

@app.route('/', methods=['GET', 'POST'])
def index():
    answer = None
    user_q = ''
    if request.method == 'POST':
        user_q = request.form.get('question','').strip()
        if user_q:
            conn = get_db_connection()
            rows = conn.execute('SELECT question, answer FROM qa').fetchall()
            conn.close()
            questions = [r['question'] for r in rows]
            # simple similarity: exact substring or closest match
            match = None
            for q in questions:
                if user_q.lower() in q.lower():
                    match = q
                    break
            if not match:
                matches = get_close_matches(user_q, questions, n=1, cutoff=0.5)
                match = matches[0] if matches else None
            if match:
                # fetch answer
                conn = get_db_connection()
                row = conn.execute('SELECT answer FROM qa WHERE question=?', (match,)).fetchone()
                conn.close()
                answer = row['answer'] if row else "Sorry, I couldn't find an answer."
            else:
                answer = "Sorry, I couldn't find an answer. Try rephrasing your question."
    return render_template('index.html', answer=answer, user_q=user_q)

# Admin auth
@app.route('/admin/login', methods=['GET','POST'])
def admin_login():
    if request.method == 'POST':
        u = request.form.get('username')
        p = request.form.get('password')
        if u == ADMIN_USER and p == ADMIN_PASS:
            session['admin'] = True
            return redirect(url_for('admin_panel'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    flash('Logged out', 'info')
    return redirect(url_for('index'))

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not session.get('admin'):
            flash('Please login as admin', 'warning')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return wrapped

@app.route('/admin')
@admin_required
def admin_panel():
    conn = get_db_connection()
    rows = conn.execute('SELECT * FROM qa ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('admin.html', rows=rows)

@app.route('/admin/add', methods=['GET','POST'])
@admin_required
def admin_add():
    if request.method == 'POST':
        q = request.form.get('question','').strip()
        a = request.form.get('answer','').strip()
        if q and a:
            conn = get_db_connection()
            conn.execute('INSERT INTO qa (question, answer) VALUES (?,?)', (q,a))
            conn.commit()
            conn.close()
            flash('Added successfully', 'success')
            return redirect(url_for('admin_panel'))
        flash('Question and answer required', 'warning')
    return render_template('edit.html', action='Add', item=None)

@app.route('/admin/edit/<int:item_id>', methods=['GET','POST'])
@admin_required
def admin_edit(item_id):
    conn = get_db_connection()
    row = conn.execute('SELECT * FROM qa WHERE id=?', (item_id,)).fetchone()
    if not row:
        conn.close()
        flash('Item not found', 'danger')
        return redirect(url_for('admin_panel'))
    if request.method == 'POST':
        q = request.form.get('question','').strip()
        a = request.form.get('answer','').strip()
        if q and a:
            conn.execute('UPDATE qa SET question=?, answer=? WHERE id=?', (q,a,item_id))
            conn.commit()
            conn.close()
            flash('Updated successfully', 'success')
            return redirect(url_for('admin_panel'))
        flash('Question and answer required', 'warning')
    conn.close()
    return render_template('edit.html', action='Edit', item=row)

@app.route('/admin/delete/<int:item_id>', methods=['POST'])
@admin_required
def admin_delete(item_id):
    conn = get_db_connection()
    conn.execute('DELETE FROM qa WHERE id=?', (item_id,))
    conn.commit()
    conn.close()
    flash('Deleted', 'info')
    return redirect(url_for('admin_panel'))

if __name__ == '__main__':
    app.run(debug=True)
