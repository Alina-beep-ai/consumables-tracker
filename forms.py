from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, SelectField, TextAreaField
from wtforms.validators import DataRequired, NumberRange

class MaterialForm(FlaskForm):
    name = StringField('Наименование', validators=[DataRequired()])
    unit = StringField('Ед. изм.', validators=[DataRequired()])
    min_stock = IntegerField('Мин. остаток', validators=[DataRequired(), NumberRange(min=0)])
    stock = IntegerField('Текущий остаток', validators=[DataRequired(), NumberRange(min=0)])

class TransactionForm(FlaskForm):
    material_id = SelectField('Материал', coerce=int, validators=[DataRequired()])
    type = SelectField('Тип', choices=[('поступление', 'Поступление'), ('списание', 'Списание')], validators=[DataRequired()])
    quantity = IntegerField('Количество', validators=[DataRequired(), NumberRange(min=1)])
    reason = TextAreaField('Причина')