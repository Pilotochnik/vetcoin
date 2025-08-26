from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import os
import json
import requests
from datetime import datetime
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from dotenv import load_dotenv
import asyncio
import threading
from notifications import get_notification_manager

# Загружаем переменные окружения
load_dotenv()

# Telegram Bot Token (замените на свой)
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '8301676492:AAFqyPkVqyxO03rZKao7hOd9ZGfbvLvBngI')
TELEGRAM_BOT_ID = os.getenv('TELEGRAM_BOT_ID', '8301676492')
TELEGRAM_BOT_USERNAME = os.getenv('TELEGRAM_BOT_USERNAME', 'veteracoin_bot')

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-here')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///vetcoin.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['TELEGRAM_BOT_ID'] = TELEGRAM_BOT_ID
app.config['TELEGRAM_BOT_USERNAME'] = TELEGRAM_BOT_USERNAME

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Модели базы данных
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    telegram_id = db.Column(db.String(50), unique=True, nullable=False)
    username = db.Column(db.String(100), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    vetcoins = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_demo = db.Column(db.Boolean, default=False)  # Флаг для демо-пользователей

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    vetcoins = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True)

class UserTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    admin_comment = db.Column(db.Text)
    admin_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Reward(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    vetcoins = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True)

class UserReward(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reward_id = db.Column(db.Integer, db.ForeignKey('reward.id'), nullable=False)
    exchanged_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuthToken(db.Model):
    """Модель для токенов авторизации через телеграм"""
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(100), unique=True, nullable=False)
    telegram_id = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_used = db.Column(db.Boolean, default=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Маршруты
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/demo-login')
def demo_login():
    """Демовход в систему"""
    # Создаем демо-пользователя
    demo_user = User.query.filter_by(telegram_id='demo_user').first()
    if not demo_user:
        demo_user = User(
            telegram_id='demo_user',
            username='demo_user',
            first_name='Демо',
            last_name='Пользователь',
            is_admin=False,
            vetcoins=1000,
            is_demo=True
        )
        db.session.add(demo_user)
        db.session.commit()
    
    login_user(demo_user)
    flash('Добро пожаловать в демо-режим! У вас есть 1000 веткоинов для тестирования.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/telegram-auth')
def telegram_auth():
    """Авторизация через Telegram с токеном"""
    token = request.args.get('token')
    
    if not token:
        flash('Ошибка авторизации: отсутствует токен', 'error')
        return redirect(url_for('login'))
    
    # Проверяем токен в базе данных
    auth_token = AuthToken.query.filter_by(token=token, is_used=False).first()
    if not auth_token:
        flash('Недействительный или уже использованный токен авторизации', 'error')
        return redirect(url_for('login'))
    
    # Проверяем, не истек ли токен (24 часа)
    if (datetime.utcnow() - auth_token.created_at).total_seconds() > 86400:
        flash('Токен авторизации истек. Запросите новый.', 'error')
        return redirect(url_for('login'))
    
    # Ищем или создаем пользователя
    user = User.query.filter_by(telegram_id=auth_token.telegram_id).first()
    if not user:
        # Создаем нового пользователя с базовыми данными
        user = User(
            telegram_id=auth_token.telegram_id,
            username=f"user_{auth_token.telegram_id}",
            first_name="Пользователь",
            last_name="Telegram",
            is_demo=False
        )
        db.session.add(user)
        db.session.commit()
        
        # Отправляем приветственное уведомление
        asyncio.run(send_welcome_notification(auth_token.telegram_id, user.first_name))
    
    # Отмечаем токен как использованный
    auth_token.is_used = True
    db.session.commit()
    
    login_user(user)
    flash(f'Добро пожаловать, {user.first_name}!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/telegram-webhook', methods=['POST'])
def telegram_webhook():
    """Webhook для получения обновлений от Telegram"""
    try:
        data = request.get_json()
        # Здесь должна быть обработка webhook данных
        # Для простоты просто возвращаем успех
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/dashboard')
@login_required
def dashboard():
    # Получаем историю действий пользователя
    user_tasks = UserTask.query.filter_by(user_id=current_user.id).order_by(UserTask.submitted_at.desc()).all()
    user_rewards = UserReward.query.filter_by(user_id=current_user.id).order_by(UserReward.exchanged_at.desc()).all()
    
    return render_template('dashboard.html', user_tasks=user_tasks, user_rewards=user_rewards)

@app.route('/tasks')
@login_required
def tasks():
    active_tasks = Task.query.filter_by(is_active=True).all()
    user_completed_tasks = UserTask.query.filter_by(user_id=current_user.id).all()
    completed_task_ids = [ut.task_id for ut in user_completed_tasks if ut.status in ['pending', 'approved']]
    
    return render_template('tasks.html', tasks=active_tasks, completed_task_ids=completed_task_ids)

@app.route('/submit-task', methods=['POST'])
@login_required
def submit_task():
    task_id = request.form.get('task_id')
    task = Task.query.get_or_404(task_id)
    
    # Проверяем, не выполнял ли пользователь уже это задание
    existing_task = UserTask.query.filter_by(user_id=current_user.id, task_id=task_id).first()
    if existing_task:
        flash('Вы уже выполняли это задание', 'error')
        return redirect(url_for('tasks'))
    
    user_task = UserTask(user_id=current_user.id, task_id=task_id)
    db.session.add(user_task)
    db.session.commit()
    
    # Отправляем уведомление о новом задании
    if not current_user.is_demo and current_user.telegram_id != 'demo_user':
        asyncio.run(send_task_notification(current_user.telegram_id, task.title, 'pending'))
    
    flash('Задание отправлено на проверку!', 'success')
    return redirect(url_for('tasks'))

@app.route('/exchange')
@login_required
def exchange():
    rewards = Reward.query.filter_by(is_active=True).all()
    return render_template('exchange.html', rewards=rewards, user_vetcoins=current_user.vetcoins)

@app.route('/exchange-reward', methods=['POST'])
@login_required
def exchange_reward():
    reward_id = request.form.get('reward_id')
    reward = Reward.query.get_or_404(reward_id)
    
    if current_user.vetcoins < reward.vetcoins:
        flash('Недостаточно веткоинов для обмена', 'error')
        return redirect(url_for('exchange'))
    
    # Обмениваем награду
    current_user.vetcoins -= reward.vetcoins
    user_reward = UserReward(user_id=current_user.id, reward_id=reward_id)
    
    db.session.add(user_reward)
    db.session.commit()
    
    # Отправляем уведомление об обмене награды
    if not current_user.is_demo and current_user.telegram_id != 'demo_user':
        asyncio.run(send_reward_notification(current_user.telegram_id, reward.title, reward.vetcoins, current_user.vetcoins))
    
    flash(f'Награда "{reward.title}" успешно получена!', 'success')
    return redirect(url_for('exchange'))

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin:
        flash('Доступ запрещен', 'error')
        return redirect(url_for('dashboard'))
    
    pending_tasks = UserTask.query.filter_by(status='pending').all()
    tasks = Task.query.all()
    rewards = Reward.query.all()
    
    return render_template('admin.html', pending_tasks=pending_tasks, tasks=tasks, rewards=rewards)

@app.route('/approve-task', methods=['POST'])
@login_required
def approve_task():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Доступ запрещен'})
    
    user_task_id = request.form.get('user_task_id')
    action = request.form.get('action')  # approve или reject
    comment = request.form.get('comment', '')
    
    user_task = UserTask.query.get_or_404(user_task_id)
    user_task.status = action
    user_task.admin_comment = comment
    user_task.admin_id = current_user.id
    
    if action == 'approve':
        # Начисляем веткоины
        task = Task.query.get(user_task.task_id)
        user_task.user.vetcoins += task.vetcoins
        
        # Отправляем уведомление о начислении веткоинов
        if not user_task.user.is_demo and user_task.user.telegram_id != 'demo_user':
            asyncio.run(send_vetcoins_notification(
                user_task.user.telegram_id, 
                task.vetcoins, 
                f"Выполнение задания: {task.title}", 
                user_task.user.vetcoins
            ))
    
    db.session.commit()
    
    # Отправляем уведомление о статусе задания
    if not user_task.user.is_demo and user_task.user.telegram_id != 'demo_user':
        asyncio.run(send_task_notification(
            user_task.user.telegram_id, 
            task.title, 
            action, 
            comment
        ))
    
    return jsonify({'success': True, 'message': 'Задание обработано'})

@app.route('/add-task', methods=['POST'])
@login_required
def add_task():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Доступ запрещен'})
    
    title = request.form.get('title')
    description = request.form.get('description')
    vetcoins = int(request.form.get('vetcoins'))
    
    task = Task(title=title, description=description, vetcoins=vetcoins)
    db.session.add(task)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Задание добавлено'})

@app.route('/add-reward', methods=['POST'])
@login_required
def add_reward():
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Доступ запрещен'})
    
    title = request.form.get('title')
    description = request.form.get('description')
    vetcoins = int(request.form.get('vetcoins'))
    
    reward = Reward(title=title, description=description, vetcoins=vetcoins)
    db.session.add(reward)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Награда добавлена'})

@app.route('/leaderboard')
@login_required
def leaderboard():
    users = User.query.order_by(User.vetcoins.desc()).all()
    return render_template('leaderboard.html', users=users)

@app.route('/download-report')
@login_required
def download_report():
    if not current_user.is_admin:
        flash('Доступ запрещен', 'error')
        return redirect(url_for('dashboard'))
    
    # Создаем PDF отчет
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    
    # Заголовок
    styles = getSampleStyleSheet()
    title = Paragraph("Отчет по сотрудникам ветеринарной клиники", styles['Title'])
    elements.append(title)
    elements.append(Paragraph("<br/><br/>", styles['Normal']))
    
    # Данные для таблицы
    users = User.query.all()
    data = [['Имя', 'Веткоины', 'Выполненных заданий']]
    
    for user in users:
        completed_tasks = UserTask.query.filter_by(user_id=user.id, status='approved').count()
        data.append([f"{user.first_name} {user.last_name}", str(user.vetcoins), str(completed_tasks)])
    
    # Создаем таблицу
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    elements.append(table)
    doc.build(elements)
    
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name='vetcoin_report.pdf', mimetype='application/pdf')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# Вспомогательные функции для уведомлений
async def send_welcome_notification(telegram_id: str, username: str):
    """Отправка приветственного уведомления"""
    notification_manager = get_notification_manager()
    await notification_manager.send_welcome_notification(telegram_id, username)

async def send_task_notification(telegram_id: str, task_title: str, status: str, admin_comment: str = None):
    """Отправка уведомления о статусе задания"""
    notification_manager = get_notification_manager()
    await notification_manager.send_task_notification(telegram_id, task_title, status, admin_comment)

async def send_vetcoins_notification(telegram_id: str, amount: int, reason: str, total_vetcoins: int):
    """Отправка уведомления о начислении веткоинов"""
    notification_manager = get_notification_manager()
    await notification_manager.send_vetcoins_notification(telegram_id, amount, reason, total_vetcoins)

async def send_reward_notification(telegram_id: str, reward_title: str, vetcoins_spent: int, remaining_vetcoins: int):
    """Отправка уведомления об обмене награды"""
    notification_manager = get_notification_manager()
    await notification_manager.send_reward_notification(telegram_id, reward_title, vetcoins_spent, remaining_vetcoins)

# Инициализация базы данных
def init_db():
    with app.app_context():
        db.create_all()
        
        # Создаем администратора по умолчанию
        admin = User.query.filter_by(telegram_id='admin').first()
        if not admin:
            admin = User(
                telegram_id='admin',
                username='admin',
                first_name='Администратор',
                last_name='Системы',
                is_admin=True,
                vetcoins=0,
                is_demo=False
            )
            db.session.add(admin)
        
        # Очищаем старые задания и награды
        Task.query.delete()
        Reward.query.delete()
        
        # Создаем новые примеры заданий
        default_tasks = [
            Task(title='Уборка общих зон клиники', description='Поддержание чистоты в общих зонах клиники', vetcoins=300),
            Task(title='Участие в решении сложного клинического случая', description='Активное участие в решении сложного клинического случая', vetcoins=500),
            Task(title='Подготовка доклада/рекомендации для внутреннего обсуждения', description='Подготовка доклада или рекомендации для внутреннего обсуждения', vetcoins=500),
            Task(title='Положительный отзыв от клиента', description='Получение положительного отзыва от клиента', vetcoins=300),
            Task(title='Активное участие в обучающих мероприятиях внутри клиники', description='Активное участие в обучающих мероприятиях внутри клиники', vetcoins=500),
            Task(title='Идея улучшения процесса обслуживания клиентов или организации труда', description='Предложение идеи по улучшению процесса обслуживания клиентов или организации труда', vetcoins=500),
            Task(title='Обучение новых сотрудников', description='Помощь в обучении новых сотрудников', vetcoins=1000),
            Task(title='Приведи сотрудника (врача, фельдшера, администратора)', description='Привлечение нового сотрудника в клинику', vetcoins=7000),
            Task(title='Статья для соцсетей', description='Написание статьи для социальных сетей клиники', vetcoins=500),
            Task(title='Видеоролик для соцсетей', description='Создание видеоролика для социальных сетей клиники', vetcoins=500)
        ]
        for task in default_tasks:
            db.session.add(task)
        
        # Создаем новые примеры наград
        default_rewards = [
            Reward(title='Фирменный мерч (толстовка)', description='Фирменная толстовка клиники', vetcoins=5000),
            Reward(title='Фирменный мерч (футболка)', description='Фирменная футболка клиники', vetcoins=3000),
            Reward(title='Новая форма', description='Новая рабочая форма', vetcoins=7000),
            Reward(title='Повышение квалификации (оплаченные курсы)', description='Оплаченные курсы повышения квалификации', vetcoins=5000),
            Reward(title='Доставка обедов на 2 дня', description='Доставка обедов в клинику на 2 дня', vetcoins=1200),
            Reward(title='Сертификаты на массаж или спа-процедуры', description='Сертификаты на массаж или спа-процедуры', vetcoins=3500),
            Reward(title='Билеты на профессиональные выставки или конференции', description='Билеты на профессиональные выставки или конференции', vetcoins=5500),
            Reward(title='Признание сотрудника квартала (премия)', description='Премия за лучшую работу в квартале', vetcoins=5000),
            Reward(title='Дополнительный выходной без потери зарплаты', description='Дополнительный выходной без потери зарплаты', vetcoins=3000)
        ]
        for reward in default_rewards:
            db.session.add(reward)
        
        db.session.commit()

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
