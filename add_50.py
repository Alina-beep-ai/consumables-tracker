from app import app, db, Material
import random

with app.app_context():
    for i in range(1, 51):
        name = f"Расходник {i}"
        if not Material.query.filter_by(name=name).first():
            db.session.add(Material(
                name=name, 
                unit='шт', 
                min_stock=random.randint(2, 10), 
                stock=random.randint(0, 20)
            ))
    db.session.commit()
    print("✅ Добавлено 50 записей для проверки пагинации!")