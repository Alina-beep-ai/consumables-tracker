from flask import render_template, request, redirect, url_for, flash, session, send_file
from flask_qrcode import QRcode  # только если используешь QR
from models import Material, Transaction, User
from forms import MaterialForm, TransactionForm
from datetime import datetime
from xlsxwriter import Workbook

qrcode = QRcode(app)  # если добавил Flask-QRcode

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    materials = Material.query.order_by(Material.name).all()
    return render_template('index.html', materials=materials, user_role=session['role'])

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            session['user_id'] = user.id
            session['role'] = user.role
            flash('✅ Вход выполнен', 'success')
            return redirect(url_for('index'))
        flash('❌ Неверный логин/пароль', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Выход выполнен', 'info')
    return redirect(url_for('login'))

@app.route('/materials')
def materials_list():
    materials = Material.query.order_by(Material.name).all()
    return render_template('materials_list.html', materials=materials)

@app.route('/material/<int:id>')
def material_card(id):
    material = Material.query.get_or_404(id)
    transactions = Transaction.query.filter_by(material_id=id).order_by(Transaction.date.desc()).all()
    return render_template('material_card.html', material=material, transactions=transactions)

@app.route('/material/new', methods=['GET', 'POST'])
def new_material():
    form = MaterialForm()
    if form.validate_on_submit():
        material = Material(**form.data)
        db.session.add(material)
        db.session.commit()
        flash('Материал добавлен', 'success')
        return redirect(url_for('materials_list'))
    return render_template('material_form.html', form=form, title='Новый материал')

@app.route('/material/<int:id>/edit', methods=['GET', 'POST'])
def edit_material(id):
    material = Material.query.get_or_404(id)
    form = MaterialForm(obj=material)
    if form.validate_on_submit():
        form.populate_obj(material)
        db.session.commit()
        flash('Материал обновлён', 'success')
        return redirect(url_for('material_card', id=id))
    return render_template('material_form.html', form=form, title='Редактирование')

@app.route('/material/<int:id>/delete', methods=['POST'])
def delete_material(id):
    material = Material.query.get_or_404(id)
    if material.stock > 0:
        flash('❌ Нельзя удалить с остатком!', 'danger')
        return redirect(url_for('material_card', id=id))
    db.session.delete(material)
    db.session.commit()
    flash('Материал удалён', 'success')
    return redirect(url_for('materials_list'))

@app.route('/transaction/new', methods=['GET', 'POST'])
def new_transaction():
    form = TransactionForm()
    form.material_id.choices = [(m.id, m.name) for m in Material.query.all()]
    if form.validate_on_submit():
        material = Material.query.get(form.material_id.data)
        if form.type.data == 'списание' and form.quantity.data > material.stock:
            flash('❌ Недостаточно материала!', 'danger')
            return render_template('transaction_form.html', form=form, title='Списание')
        tx = Transaction(**form.data, user_id=session['user_id'])
        if form.type.data == 'поступление':
            material.stock += form.quantity.data
        else:
            material.stock -= form.quantity.data
        db.session.add(tx)
        db.session.commit()
        flash('Операция зарегистрирована', 'success')
        return redirect(url_for('material_card', id=material.id))
    return render_template('transaction_form.html', form=form, title='Новая операция')

@app.route('/reports')
def reports():
    materials = Material.query.all()
    return render_template('reports.html', materials=materials)

@app.route('/export_excel')
def export_excel():
    wb = Workbook('Отчёты_расходные_материалы.xlsx')
    ws = wb.add_worksheet('Остатки')
    ws.write_row(0, 0, ['Наименование', 'Ед.изм.', 'Остаток', 'Мин.остаток'])
    for m in Material.query.all():
        ws.write_row(1, 0, [m.name, m.unit, m.stock, m.min_stock])
    ws2 = wb.add_worksheet('Движения')
    ws2.write_row(0, 0, ['Дата', 'Материал', 'Тип', 'Кол-во', 'Причина', 'Кто'])
    for t in Transaction.query.order_by(Transaction.date.desc()).limit(100):
        material = Material.query.get(t.material_id)
        user = User.query.get(t.user_id)
        ws2.write_row(1, 0, [t.date, material.name, t.type, t.quantity, t.reason, user.username])
    wb.close()
    return send_file('Отчёты_расходные_материалы.xlsx', as_attachment=True)