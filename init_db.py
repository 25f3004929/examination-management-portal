from flask import Flask
from werkzeug.security import generate_password_hash
from models import db, User

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///emp.db'

db.init_app(app)

def create_database_and_admin():
    with app.app_context():
        db.create_all()

        existing_admin = User.query.filter_by(role='Admin').first()

        if not existing_admin:
            admin = User(
                name = 'System Admin',
                email = 'admin@emp.local',
                password = generate_password_hash('admin123'),
                role = 'Admin'
            )

            db.session.add(admin)
            db.session.commit()
            print("Database created and admin user seeding completed.")
        else:
            print("Database already exist. Admin user is already present")

if __name__ == '__main__':
    create_database_and_admin()
    