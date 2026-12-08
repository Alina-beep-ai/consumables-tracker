from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, SelectField, TextAreaField
from wtforms.validators import DataRequired, NumberRange
from werkzeug.security import generate_password_hash, check_password_hash
from xlsxwriter import Workbook
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'секретный_ключ_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///consumables.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ====================== МОДЕЛИ ======================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)  # Увеличили длину для хеша
    role = db.Column(db.String(20), nullable=False)

class Material(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    min_stock = db.Column(db.Integer, nullable=False)
    stock = db.Column(db.Integer, default=0)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey('material.id'), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Date, default=datetime.utcnow)
    reason = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

# ====================== ФОРМЫ ======================
class MaterialForm(FlaskForm):
    name = StringField('Наименование', validators=[DataRequired(message="Пожалуйста, введите наименование материала")])
    unit = StringField('Ед. изм.', validators=[DataRequired(message="Пожалуйста, укажите единицу измерения")])
    min_stock = IntegerField('Мин. остаток', validators=[DataRequired(message="Поле не может быть пустым"), NumberRange(min=0, message="Значение не может быть отрицательным")])
    stock = IntegerField('Текущий остаток', validators=[DataRequired(message="Поле не может быть пустым"), NumberRange(min=0, message="Значение не может быть отрицательным")])

class TransactionForm(FlaskForm):
    material_id = SelectField('Материал', coerce=int, validators=[DataRequired(message="Выберите материал из списка")])
    type = SelectField('Тип', choices=[('поступление', 'Поступление'), ('списание', 'Списание')], validators=[DataRequired(message="Выберите тип операции")])
    quantity = IntegerField('Количество', validators=[DataRequired(message="Пожалуйста, введите количество"), NumberRange(min=1, message="Количество должно быть больше нуля")])
    reason = TextAreaField('Причина')

class UserForm(FlaskForm):
    username = StringField('Логин', validators=[DataRequired(message="Введите логин для сотрудника")])
    password = StringField('Пароль', validators=[DataRequired(message="Придумайте пароль")])
    role = SelectField('Роль', choices=[('кладовщик', 'Кладовщик'), ('менеджер', 'Менеджер')], validators=[DataRequired(message="Выберите роль")])

# ====================== РОУТЫ ======================
@app.route('/')
def index():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
        
    search = request.args.get('search', '').strip()
    filter_deficit = request.args.get('deficit', '')
    
    query = Material.query
    if search: 
        query = query.filter(Material.name.ilike(f'%{search}%'))
    if filter_deficit == '1': 
        query = query.filter(Material.stock <= Material.min_stock)
        
    materials = query.order_by(Material.name).all()
    
    total_materials = Material.query.count()
    deficit_count = Material.query.filter(Material.stock <= Material.min_stock).count()
    total_ops = Transaction.query.count()
    
    return render_template('index.html', materials=materials, user_role=session['role'],
                           total_materials=total_materials, deficit_count=deficit_count, 
                           total_ops=total_ops, search=search, filter_deficit=filter_deficit)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        # Проверка хеша пароля
        if user and check_password_hash(user.password, request.form.get('password')):
            session['user_id'] = user.id
            session['role'] = user.role
            return redirect(url_for('index'))
        flash('❌ Неверный логин/пароль', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/materials')
def materials_list():
    if 'user_id' not in session: return redirect(url_for('login'))
    materials = Material.query.order_by(Material.name).all()
    return render_template('materials_list.html', materials=materials, user_role=session['role'])

@app.route('/reports')
def reports():
    if 'user_id' not in session: return redirect(url_for('login'))
    materials = Material.query.all()
    deficit_count = sum(1 for m in materials if m.stock <= m.min_stock)
    return render_template('reports.html', materials=materials, user_role=session['role'], deficit_count=deficit_count)

@app.route('/material/<int:id>')
def material_card(id):
    if 'user_id' not in session: return redirect(url_for('login'))
    material = Material.query.get_or_404(id)
    transactions = Transaction.query.filter_by(material_id=id).order_by(Transaction.date.desc()).all()
    return render_template('material_card.html', material=material, transactions=transactions, user_role=session['role'])

@app.route('/material/new', methods=['GET', 'POST'])
def new_material():
    if 'user_id' not in session or session['role'] != 'кладовщик': return redirect(url_for('index'))
    form = MaterialForm()
    if form.validate_on_submit():
        db.session.add(Material(name=form.name.data, unit=form.unit.data, min_stock=form.min_stock.data, stock=form.stock.data))
        db.session.commit()
        flash('✅ Материал добавлен', 'success')
        return redirect(url_for('index'))
    return render_template('material_form.html', form=form, title='Новый материал')

@app.route('/material/<int:id>/delete', methods=['POST'])
def delete_material(id):
    if 'user_id' not in session or session['role'] != 'кладовщик':
        flash('❌ Доступ только для кладовщика', 'danger')
        return redirect(url_for('index'))
        
    material = Material.query.get_or_404(id)
    if material.stock > 0:
        flash('❌ Нельзя удалить материал, пока он есть на складе! Сначала спишите его.', 'danger')
        return redirect(url_for('material_card', id=id))
        
    Transaction.query.filter_by(material_id=id).delete()
    db.session.delete(material)
    db.session.commit()
    flash('✅ Материал удален', 'success')
    return redirect(url_for('materials_list'))

@app.route('/transaction/new', methods=['GET', 'POST'])
def new_transaction():
    if 'user_id' not in session: return redirect(url_for('login'))
    form = TransactionForm()
    form.material_id.choices = [(m.id, m.name) for m in Material.query.all()]
    if form.validate_on_submit():
        material = Material.query.get(form.material_id.data)
        if form.type.data == 'списание' and form.quantity.data > material.stock:
            flash('❌ Недостаточно материала!', 'danger')
            return render_template('transaction_form.html', form=form, title='Операция')
        tx = Transaction(material_id=material.id, type=form.type.data, quantity=form.quantity.data, reason=form.reason.data, user_id=session['user_id'])
        material.stock += form.quantity.data if form.type.data == 'поступление' else -form.quantity.data
        db.session.add(tx)
        db.session.commit()
        flash('✅ Операция проведена', 'success')
        return redirect(url_for('material_card', id=material.id))
    return render_template('transaction_form.html', form=form, title='Новая операция')

@app.route('/users')
def users_list():
    if 'user_id' not in session or session['role'] != 'кладовщик':
        flash('❌ Доступ только для кладовщика', 'danger')
        return redirect(url_for('index'))
    users = User.query.all()
    return render_template('users_list.html', users=users)

@app.route('/user/new', methods=['GET', 'POST'])
def new_user():
    if 'user_id' not in session or session['role'] != 'кладовщик':
        flash('❌ Доступ только для кладовщика', 'danger')
        return redirect(url_for('index'))
    
    form = UserForm()
    if form.validate_on_submit():
        existing_user = User.query.filter_by(username=form.username.data).first()
        if existing_user:
            flash('❌ Пользователь с таким логином уже существует', 'danger')
        else:
            # Хешируем пароль нового сотрудника
            hashed_pw = generate_password_hash(form.password.data)
            new_u = User(username=form.username.data, password=hashed_pw, role=form.role.data)
            db.session.add(new_u)
            db.session.commit()
            flash('✅ Сотрудник успешно добавлен', 'success')
            return redirect(url_for('users_list'))
    return render_template('user_form.html', form=form)

@app.route('/export_excel')
def export_excel():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    
    date_str = datetime.now().strftime('%d_%m_%Y')
    filename = f'Остатки на складе_{date_str}.xlsx'
        
    wb = Workbook(filename)
    ws = wb.add_worksheet('Остатки')
    ws.write_row(0, 0, ['Наименование', 'Ед.изм.', 'Остаток', 'Мин.остаток'])
    
    row = 1 
    for m in Material.query.all():
        ws.write_row(row, 0, [m.name, m.unit, m.stock, m.min_stock])
        row += 1  
        
    ws2 = wb.add_worksheet('Движения')
    ws2.write_row(0, 0, ['Дата', 'Материал', 'Тип', 'Кол-во', 'Причина', 'Кто'])
    
    row2 = 1
    for t in Transaction.query.order_by(Transaction.date.desc()).all():
        material = Material.query.get(t.material_id)
        user = User.query.get(t.user_id)
        ws2.write_row(row2, 0, [str(t.date), material.name if material else '', t.type, t.quantity, t.reason or '', user.username if user else ''])
        row2 += 1
        
    wb.close()
    return send_file(filename, as_attachment=True, download_name=filename)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Создаем пользователей с ХЕШИРОВАННЫМИ паролями
        if not User.query.first():
            admin_pw = generate_password_hash('123')
            manager_pw = generate_password_hash('123')
            db.session.add_all([
                User(username='кладовщик', password=admin_pw, role='кладовщик'), 
                User(username='менеджер', password=manager_pw, role='менеджер')
            ])
            db.session.commit()
    app.run(debug=True)