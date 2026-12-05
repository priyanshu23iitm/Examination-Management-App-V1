import os
from flask import Flask
from flask_login import LoginManager
from werkzeug.security import generate_password_hash

from config import Config
from models import db
from models.models import User, ProfilePermission

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Ensure instance folder exists for SQLite database
    os.makedirs(os.path.join(app.root_path, 'instance'), exist_ok=True)

    # Initialize database
    db.init_app(app)

    # Initialize Flask-Login
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register Blueprints
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.examiner import examiner_bp
    from routes.student import student_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(examiner_bp, url_prefix='/examiner')
    app.register_blueprint(student_bp, url_prefix='/student')

    # Programmatically create tables and pre-seed Admin & Permissions
    with app.app_context():
        db.create_all()
        seed_initial_data()

    return app


def seed_initial_data():
    # 1. Pre-existing Admin superuser (as required by project guidelines)
    admin_email = 'priyanshu@gmail.com'
    existing_admin = User.query.filter_by(email=admin_email).first()
    if not existing_admin:
        admin_user = User(
            full_name='Priyanshu Ranjan',
            email=admin_email,
            password_hash=generate_password_hash('Priyanshu@123'),
            role='admin',
            phone='9999999999',
            department='Administration',
            status='active'
        )
        db.session.add(admin_user)

    # 2. Default Profile Edit Permissions (All False initially; only password is editable)
    for role_name in ['examiner', 'student']:
        perm = ProfilePermission.query.filter_by(role=role_name).first()
        if not perm:
            new_perm = ProfilePermission(
                role=role_name,
                can_edit_name=False,
                can_edit_email=False,
                can_edit_phone=False,
                can_edit_department=False
            )
            db.session.add(new_perm)

    db.session.commit()


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=7777)