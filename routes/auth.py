from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from models import db
from models.models import User, ProfilePermission

auth_bp = Blueprint('auth', __name__)


# Helper function to redirect user based on their role
def redirect_by_role(role):
    if role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif role == 'examiner':
        return redirect(url_for('examiner.dashboard'))
    else:
        return redirect(url_for('student.dashboard'))


# ---------------------------------------------------------
# 1. LANDING / HOME PAGE
# ---------------------------------------------------------
@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)
    return render_template('index.html')


# ---------------------------------------------------------
# 2. LOGIN ROUTE (Admin, Examiner, Student)
# ---------------------------------------------------------
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password_hash, password):
            flash('Invalid email or password. Please try again.', 'danger')
            return redirect(url_for('auth.login'))

        # Account status check for both Examiners and Students
        if user.status == 'deactivated':
            flash('Your account has been deactivated by Admin.', 'danger')
            return redirect(url_for('auth.login'))

        if user.role == 'examiner' and user.status == 'pending':
            flash('Your examiner account is pending Admin approval.', 'warning')
            return redirect(url_for('auth.login'))

        login_user(user)
        flash(f'Welcome back, {user.full_name}!', 'success')
        return redirect_by_role(user.role)

    return render_template('login.html')


# ---------------------------------------------------------
# 3. REGISTER ROUTE (Only Examiner & Student; No Admin)
# ---------------------------------------------------------
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        role = request.form.get('role', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()

        # Basic server-side validation
        if role not in ['examiner', 'student']:
            flash('Please select a valid role (Examiner or Student).', 'danger')
            return redirect(url_for('auth.register'))

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('auth.register'))

        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'danger')
            return redirect(url_for('auth.register'))

        # Examiners start as 'pending' until approved by Admin; Students are 'active'
        initial_status = 'pending' if role == 'examiner' else 'active'

        new_user = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role=role,
            phone=phone,
            department=department,
            status=initial_status
        )
        db.session.add(new_user)
        db.session.commit()

        if role == 'examiner':
            flash('Registration successful! Please wait for Admin approval before logging in.', 'info')
        else:
            flash('Registration successful! You can now log in.', 'success')

        return redirect(url_for('auth.login'))

    return render_template('register.html')


# ---------------------------------------------------------
# 4. LOGOUT ROUTE
# ---------------------------------------------------------
@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


# ---------------------------------------------------------
# 5. PROFILE OPTION 1: CHECK PROFILE (Read-Only, No Password)
# ---------------------------------------------------------
@auth_bp.route('/profile/view')
@login_required
def view_profile():
    return render_template('profile_view.html', user=current_user)


# ---------------------------------------------------------
# 6. PROFILE OPTION 2: EDIT PROFILE (Permission-Controlled)
# ---------------------------------------------------------
@auth_bp.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    # Fetch permissions for examiner or student; admin has full control
    if current_user.role == 'admin':
        perms = {
            'can_edit_name': True,
            'can_edit_email': True,
            'can_edit_phone': True,
            'can_edit_department': True
        }
    else:
        perm_record = ProfilePermission.query.filter_by(role=current_user.role).first()
        perms = {
            'can_edit_name': perm_record.can_edit_name if perm_record else False,
            'can_edit_email': perm_record.can_edit_email if perm_record else False,
            'can_edit_phone': perm_record.can_edit_phone if perm_record else False,
            'can_edit_department': perm_record.can_edit_department if perm_record else False
        }

    if request.method == 'POST':
        updated = False

        if perms['can_edit_name'] and 'full_name' in request.form:
            new_name = request.form.get('full_name', '').strip()
            if new_name:
                current_user.full_name = new_name
                updated = True

        if perms['can_edit_email'] and 'email' in request.form:
            new_email = request.form.get('email', '').strip().lower()
            if new_email and new_email != current_user.email:
                if User.query.filter_by(email=new_email).first():
                    flash('Email already in use by another account.', 'danger')
                    return redirect(url_for('auth.edit_profile'))
                current_user.email = new_email
                updated = True

        if perms['can_edit_phone'] and 'phone' in request.form:
            current_user.phone = request.form.get('phone', '').strip()
            updated = True

        if perms['can_edit_department'] and 'department' in request.form:
            current_user.department = request.form.get('department', '').strip()
            updated = True

        if updated:
            db.session.commit()
            flash('Profile updated successfully.', 'success')

        return redirect(url_for('auth.edit_profile'))

    return render_template('profile_edit.html', user=current_user, perms=perms)


# ---------------------------------------------------------
# 7. PROFILE OPTION 3: CHANGE PASSWORD PAGE
# ---------------------------------------------------------
@auth_bp.route('/profile/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Rule 1: Check current password FIRST (even if new & confirm don't match)
        if not check_password_hash(current_user.password_hash, current_password):
            flash('current password is wrong', 'danger')
            return redirect(url_for('auth.change_password'))

        # Rule 2: Check if new password and confirm password match
        if new_password != confirm_password:
            flash('new created password not matched', 'danger')
            return redirect(url_for('auth.change_password'))

        # Rule 3: Everything valid -> Update password & show green alert
        current_user.password_hash = generate_password_hash(new_password)
        db.session.commit()
        flash('your password is updated successfully', 'success')
        return redirect(url_for('auth.change_password'))

    return render_template('change_password.html')