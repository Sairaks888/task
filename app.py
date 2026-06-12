from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import json
import re
import os
from datetime import datetime
from functools import wraps
import base64

app = Flask(__name__)
# Используем секретный ключ из переменных окружения или генерируем свой
app.secret_key = os.environ.get('SECRET_KEY', 'your-secret-key-here-change-it')
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB для изображений

# Пути к файлам в Render (используем /tmp для временных файлов)
USERS_FILE = '/tmp/web_users.json'
PROJECTS_FILE = '/tmp/user_projects.json'

def load_users():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_users(users):
    try:
        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(users, f, ensure_ascii=False, indent=2)
        return True
    except:
        return False

def load_projects():
    if os.path.exists(PROJECTS_FILE):
        try:
            with open(PROJECTS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_projects(projects):
    try:
        with open(PROJECTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(projects, f, ensure_ascii=False, indent=2)
        return True
    except:
        return False

def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email)

def validate_password(password):
    if len(password) < 6:
        return False, "Пароль должен содержать минимум 6 символов"
    if not re.search(r'[A-Z]', password):
        return False, "Пароль должен содержать хотя бы одну заглавную букву"
    if not re.search(r'[0-9]', password):
        return False, "Пароль должен содержать хотя бы одну цифру"
    return True, "OK"

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def home():
    if 'username' in session:
        return redirect(url_for('projects'))
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Некорректные данные'})
        
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        
        if not username or not email or not password:
            return jsonify({'success': False, 'message': 'Заполните все поля'})
        
        users = load_users()
        
        if username in users:
            return jsonify({'success': False, 'message': 'Это имя уже используется'})
        
        if not validate_email(email):
            return jsonify({'success': False, 'message': 'Пожалуйста, укажите корректный email'})
        
        is_valid, msg = validate_password(password)
        if not is_valid:
            return jsonify({'success': False, 'message': msg})
        
        users[username] = {
            'email': email,
            'password': password,
            'registered_at': datetime.now().strftime("%d.%m.%Y %H:%M"),
            'is_active': True
        }
        
        if not save_users(users):
            return jsonify({'success': False, 'message': 'Ошибка сохранения данных'})
        
        projects = load_projects()
        projects[username] = []
        save_projects(projects)
        
        session['username'] = username
        session.permanent = True
        
        return jsonify({'success': True, 'message': 'Добро пожаловать!', 'redirect': '/projects'})
    
    except Exception as e:
        print(f"Ошибка регистрации: {e}")
        return jsonify({'success': False, 'message': 'Ошибка сервера'})

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Некорректные данные'})
        
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or not password:
            return jsonify({'success': False, 'message': 'Заполните все поля'})
        
        users = load_users()
        
        if username in users and users[username]['password'] == password:
            session['username'] = username
            session.permanent = True
            return jsonify({'success': True, 'message': 'С возвращением!', 'redirect': '/projects'})
        
        return jsonify({'success': False, 'message': 'Неверное имя или пароль'})
    
    except Exception as e:
        print(f"Ошибка входа: {e}")
        return jsonify({'success': False, 'message': 'Ошибка сервера'})

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('home'))

@app.route('/projects')
@login_required
def projects():
    return render_template('projects.html', username=session['username'])

@app.route('/api/projects', methods=['GET'])
@login_required
def get_projects():
    try:
        projects = load_projects()
        username = session['username']
        user_projects = projects.get(username, [])
        return jsonify({'success': True, 'projects': user_projects})
    except Exception as e:
        print(f"Ошибка загрузки проектов: {e}")
        return jsonify({'success': False, 'message': 'Ошибка загрузки'})

@app.route('/api/projects', methods=['POST'])
@login_required
def create_project():
    try:
        data = request.get_json()
        
        title = data.get('title', '').strip()
        description = data.get('description', '')
        duration = data.get('duration', '')
        price = data.get('price', '')
        start_date = data.get('start_date', '')
        end_date = data.get('end_date', '')
        cover = data.get('cover', '')
        
        if not title:
            return jsonify({'success': False, 'message': 'Введите название проекта'})
        
        projects = load_projects()
        username = session['username']
        
        if username not in projects:
            projects[username] = []
        
        new_project = {
            'id': int(datetime.now().timestamp() * 1000),
            'title': title,
            'description': description,
            'duration': duration,
            'price': price,
            'start_date': start_date,
            'end_date': end_date,
            'cover': cover,
            'created_at': datetime.now().strftime("%d.%m.%Y %H:%M"),
            'updated_at': datetime.now().strftime("%d.%m.%Y %H:%M")
        }
        
        projects[username].insert(0, new_project)
        save_projects(projects)
        
        return jsonify({'success': True, 'project': new_project})
    
    except Exception as e:
        print(f"Ошибка создания проекта: {e}")
        return jsonify({'success': False, 'message': 'Ошибка создания'})

@app.route('/api/projects/<int:project_id>', methods=['PUT'])
@login_required
def update_project(project_id):
    try:
        data = request.get_json()
        
        title = data.get('title', '').strip()
        description = data.get('description', '')
        duration = data.get('duration', '')
        price = data.get('price', '')
        start_date = data.get('start_date', '')
        end_date = data.get('end_date', '')
        cover = data.get('cover', '')
        
        projects = load_projects()
        username = session['username']
        
        for project in projects.get(username, []):
            if project['id'] == project_id:
                project['title'] = title or 'Без названия'
                project['description'] = description
                project['duration'] = duration
                project['price'] = price
                project['start_date'] = start_date
                project['end_date'] = end_date
                if cover:
                    project['cover'] = cover
                project['updated_at'] = datetime.now().strftime("%d.%m.%Y %H:%M")
                save_projects(projects)
                return jsonify({'success': True, 'project': project})
        
        return jsonify({'success': False, 'message': 'Проект не найден'})
    
    except Exception as e:
        print(f"Ошибка обновления: {e}")
        return jsonify({'success': False, 'message': 'Ошибка обновления'})

@app.route('/api/projects/<int:project_id>', methods=['DELETE'])
@login_required
def delete_project(project_id):
    try:
        projects = load_projects()
        username = session['username']
        
        if username in projects:
            projects[username] = [project for project in projects[username] if project['id'] != project_id]
            save_projects(projects)
            return jsonify({'success': True})
        
        return jsonify({'success': False, 'message': 'Проект не найден'})
    
    except Exception as e:
        print(f"Ошибка удаления: {e}")
        return jsonify({'success': False, 'message': 'Ошибка удаления'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"Сервер запускается на порту {port}")
    app.run(host='0.0.0.0', port=port)