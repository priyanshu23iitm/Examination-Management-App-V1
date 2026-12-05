from datetime import datetime
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from sqlalchemy import or_

from models import db
from models.models import (
    User, ProfilePermission, Course, Examination,
    ExaminationRubric, ExaminationSlot, Booking
)

admin_bp = Blueprint('admin', __name__)


# Decorator to ensure only Admin can access these routes
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Administrator privileges required.', 'danger')
            return redirect(url_for('auth.index'))
        return f(*args, **kwargs)
    return decorated_function


# ---------------------------------------------------------
# 1. ADMIN DASHBOARD (KPIs & Recent Overview)
# ---------------------------------------------------------
@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_courses = Course.query.count()
    total_exams = Examination.query.count()
    total_examiners = User.query.filter_by(role='examiner').count()
    total_students = User.query.filter_by(role='student').count()
    total_slots = ExaminationSlot.query.count()
    total_bookings = Booking.query.count()

    pending_examiners = User.query.filter_by(role='examiner', status='pending').all()
    recent_bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(8).all()

    return render_template(
        'admin/dashboard.html',
        total_courses=total_courses,
        total_exams=total_exams,
        total_examiners=total_examiners,
        total_students=total_students,
        total_slots=total_slots,
        total_bookings=total_bookings,
        pending_examiners=pending_examiners,
        recent_bookings=recent_bookings
    )


# ---------------------------------------------------------
# 2. MANAGE COURSES (Create, Edit, Remove)
# ---------------------------------------------------------
@admin_bp.route('/courses', methods=['GET', 'POST'])
@login_required
@admin_required
def courses():
    if request.method == 'POST':
        course_code = request.form.get('course_code', '').strip().upper()
        course_name = request.form.get('course_name', '').strip()
        description = request.form.get('description', '').strip()
        status = request.form.get('status', 'Active')

        if Course.query.filter_by(course_code=course_code).first():
            flash('A course with this code already exists.', 'danger')
            return redirect(url_for('admin.courses'))

        new_course = Course(
            course_code=course_code,
            course_name=course_name,
            description=description,
            status=status
        )
        db.session.add(new_course)
        db.session.commit()
        flash('Course created successfully.', 'success')
        return redirect(url_for('admin.courses'))

    search_q = request.args.get('q', '').strip()
    query = Course.query
    if search_q:
        query = query.filter(
            or_(
                Course.course_code.ilike(f'%{search_q}%'),
                Course.course_name.ilike(f'%{search_q}%')
            )
        )
    all_courses = query.order_by(Course.id.desc()).all()
    return render_template('admin/courses.html', courses=all_courses, search_q=search_q)


@admin_bp.route('/courses/edit/<int:course_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_course(course_id):
    course = Course.query.get_or_404(course_id)
    if request.method == 'POST':
        course.course_code = request.form.get('course_code', '').strip().upper()
        course.course_name = request.form.get('course_name', '').strip()
        course.description = request.form.get('description', '').strip()
        course.status = request.form.get('status', 'Active')

        db.session.commit()
        flash('Course updated successfully.', 'success')
        return redirect(url_for('admin.courses'))

    return render_template('admin/course_edit.html', course=course)


@admin_bp.route('/courses/delete/<int:course_id>', methods=['POST'])
@login_required
@admin_required
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    db.session.commit()
    flash('Course removed successfully.', 'info')
    return redirect(url_for('admin.courses'))


# ---------------------------------------------------------
# 3. MANAGE EXAMINATIONS (Create, Edit, Delete, Timelines, Status)
# ---------------------------------------------------------
@admin_bp.route('/examinations', methods=['GET', 'POST'])
@login_required
@admin_required
def examinations():
    if request.method == 'POST':
        course_id = int(request.form.get('course_id'))
        examiner_id = request.form.get('examiner_id')
        examiner_id = int(examiner_id) if examiner_id else None

        exam_name = request.form.get('exam_name', '').strip()
        exam_type = request.form.get('exam_type', 'Viva')
        duration_minutes = int(request.form.get('duration_minutes', 30))
        max_marks = float(request.form.get('max_marks', 100))

        slot_creation_start = datetime.strptime(request.form.get('slot_creation_start'), '%Y-%m-%d').date()
        slot_creation_end = datetime.strptime(request.form.get('slot_creation_end'), '%Y-%m-%d').date()
        slot_booking_start = datetime.strptime(request.form.get('slot_booking_start'), '%Y-%m-%d').date()
        slot_booking_end = datetime.strptime(request.form.get('slot_booking_end'), '%Y-%m-%d').date()
        status = request.form.get('status', 'Draft')

        new_exam = Examination(
            course_id=course_id,
            examiner_id=examiner_id,
            exam_name=exam_name,
            exam_type=exam_type,
            duration_minutes=duration_minutes,
            max_marks=max_marks,
            slot_creation_start=slot_creation_start,
            slot_creation_end=slot_creation_end,
            slot_booking_start=slot_booking_start,
            slot_booking_end=slot_booking_end,
            status=status
        )
        db.session.add(new_exam)
        db.session.commit()
        flash('Examination created successfully.', 'success')
        return redirect(url_for('admin.examinations'))

    search_q = request.args.get('q', '').strip()
    query = Examination.query
    if search_q:
        if search_q.isdigit():
            query = query.filter(Examination.id == int(search_q))
        else:
            query = query.filter(Examination.exam_name.ilike(f'%{search_q}%'))

    exams = query.order_by(Examination.id.desc()).all()
    courses = Course.query.filter_by(status='Active').all()
    examiners = User.query.filter_by(role='examiner', status='approved').all()

    return render_template(
        'admin/examinations.html',
        exams=exams,
        courses=courses,
        examiners=examiners,
        search_q=search_q
    )


@admin_bp.route('/examinations/edit/<int:exam_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_examination(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if request.method == 'POST':
        exam.course_id = int(request.form.get('course_id'))
        examiner_id = request.form.get('examiner_id')
        exam.examiner_id = int(examiner_id) if examiner_id else None

        exam.exam_name = request.form.get('exam_name', '').strip()
        exam.exam_type = request.form.get('exam_type', 'Viva')
        exam.duration_minutes = int(request.form.get('duration_minutes', 30))
        exam.max_marks = float(request.form.get('max_marks', 100))

        exam.slot_creation_start = datetime.strptime(request.form.get('slot_creation_start'), '%Y-%m-%d').date()
        exam.slot_creation_end = datetime.strptime(request.form.get('slot_creation_end'), '%Y-%m-%d').date()
        exam.slot_booking_start = datetime.strptime(request.form.get('slot_booking_start'), '%Y-%m-%d').date()
        exam.slot_booking_end = datetime.strptime(request.form.get('slot_booking_end'), '%Y-%m-%d').date()
        exam.status = request.form.get('status', 'Draft')

        # If examiner assignment changed, also update existing slots for this exam if needed
        if exam.examiner_id:
            for slot in exam.slots:
                slot.examiner_id = exam.examiner_id

        db.session.commit()
        flash('Examination details and timelines updated.', 'success')
        return redirect(url_for('admin.examinations'))

    courses = Course.query.all()
    examiners = User.query.filter_by(role='examiner', status='approved').all()
    return render_template('admin/exam_edit.html', exam=exam, courses=courses, examiners=examiners)


# Quick toggle to open/close Slot Creation or Student Booking
@admin_bp.route('/examinations/status/<int:exam_id>', methods=['POST'])
@login_required
@admin_required
def change_exam_status(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    new_status = request.form.get('new_status')
    if new_status in ['Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed']:
        exam.status = new_status
        db.session.commit()
        flash(f'Examination "{exam.exam_name}" status changed to {new_status}.', 'info')
    return redirect(url_for('admin.examinations'))


@admin_bp.route('/examinations/delete/<int:exam_id>', methods=['POST'])
@login_required
@admin_required
def delete_examination(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash('Examination deleted.', 'info')
    return redirect(url_for('admin.examinations'))


# ---------------------------------------------------------
# 4. MANAGE EXAMINATION RUBRICS
# ---------------------------------------------------------
@admin_bp.route('/examinations/<int:exam_id>/rubrics', methods=['GET', 'POST'])
@login_required
@admin_required
def manage_rubrics(exam_id):
    exam = Examination.query.get_or_404(exam_id)

    if request.method == 'POST':
        criterion_name = request.form.get('criterion_name', '').strip()
        max_marks = float(request.form.get('max_marks', 10))
        weightage = float(request.form.get('weightage', 0))
        description = request.form.get('description', '').strip()

        rubric = ExaminationRubric(
            exam_id=exam.id,
            criterion_name=criterion_name,
            max_marks=max_marks,
            weightage=weightage,
            description=description
        )
        db.session.add(rubric)
        db.session.commit()
        flash('Rubric criterion added.', 'success')
        return redirect(url_for('admin.manage_rubrics', exam_id=exam.id))

    rubrics = ExaminationRubric.query.filter_by(exam_id=exam.id).all()
    return render_template('admin/rubrics.html', exam=exam, rubrics=rubrics)


@admin_bp.route('/rubrics/delete/<int:rubric_id>', methods=['POST'])
@login_required
@admin_required
def delete_rubric(rubric_id):
    rubric = ExaminationRubric.query.get_or_404(rubric_id)
    exam_id = rubric.exam_id
    db.session.delete(rubric)
    db.session.commit()
    flash('Rubric criterion removed.', 'info')
    return redirect(url_for('admin.manage_rubrics', exam_id=exam_id))


# ---------------------------------------------------------
# 5. MANAGE EXAMINERS (Add, Approve, Deactivate, Search)
# ---------------------------------------------------------
@admin_bp.route('/examiners', methods=['GET', 'POST'])
@login_required
@admin_required
def examiners():
    # Admin can also manually add an examiner
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()
        password = request.form.get('password', 'examiner123')

        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
            return redirect(url_for('admin.examiners'))

        new_examiner = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role='examiner',
            phone=phone,
            department=department,
            status='approved'
        )
        db.session.add(new_examiner)
        db.session.commit()
        flash('New examiner added and approved.', 'success')
        return redirect(url_for('admin.examiners'))

    search_q = request.args.get('q', '').strip()
    status_filter = request.args.get('status', 'all')

    query = User.query.filter_by(role='examiner')
    if status_filter in ['pending', 'approved', 'deactivated']:
        query = query.filter_by(status=status_filter)

    if search_q:
        if search_q.isdigit():
            query = query.filter(User.id == int(search_q))
        else:
            query = query.filter(
                or_(
                    User.full_name.ilike(f'%{search_q}%'),
                    User.email.ilike(f'%{search_q}%'),
                    User.department.ilike(f'%{search_q}%')
                )
            )

    examiner_list = query.order_by(User.id.desc()).all()
    return render_template(
        'admin/examiners.html',
        examiners=examiner_list,
        search_q=search_q,
        status_filter=status_filter
    )


@admin_bp.route('/examiners/status/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def update_examiner_status(user_id):
    examiner = User.query.get_or_404(user_id)
    new_status = request.form.get('status')
    if examiner.role == 'examiner' and new_status in ['approved', 'deactivated', 'pending']:
        examiner.status = new_status
        db.session.commit()
        flash(f'Examiner {examiner.full_name} status updated to {new_status.capitalize()}.', 'success')
    return redirect(url_for('admin.examiners'))


# ---------------------------------------------------------
# 6. MANAGE STUDENTS (Add, Activate, Deactivate, Search)
# ---------------------------------------------------------
@admin_bp.route('/students', methods=['GET', 'POST'])
@login_required
@admin_required
def students():
    # Admin can directly add a new student
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()
        password = request.form.get('password', 'student123')

        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'danger')
            return redirect(url_for('admin.students'))

        new_student = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role='student',
            phone=phone,
            department=department,
            status='active'
        )
        db.session.add(new_student)
        db.session.commit()
        flash('New student added successfully.', 'success')
        return redirect(url_for('admin.students'))

    search_q = request.args.get('q', '').strip()
    status_filter = request.args.get('status', 'all')

    query = User.query.filter_by(role='student')
    if status_filter in ['active', 'deactivated']:
        query = query.filter_by(status=status_filter)

    if search_q:
        if search_q.isdigit():
            query = query.filter(User.id == int(search_q))
        else:
            query = query.filter(
                or_(
                    User.full_name.ilike(f'%{search_q}%'),
                    User.email.ilike(f'%{search_q}%'),
                    User.department.ilike(f'%{search_q}%')
                )
            )

    student_list = query.order_by(User.id.desc()).all()
    return render_template(
        'admin/students.html',
        students=student_list,
        search_q=search_q,
        status_filter=status_filter
    )


@admin_bp.route('/students/status/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def update_student_status(user_id):
    student = User.query.get_or_404(user_id)
    new_status = request.form.get('status')
    if student.role == 'student' and new_status in ['active', 'deactivated']:
        student.status = new_status
        db.session.commit()
        flash(f'Student {student.full_name} status updated to {new_status.capitalize()}.', 'success')
    return redirect(url_for('admin.students'))

# ---------------------------------------------------------
# 7. VIEW SLOTS, BOOKINGS, RESCHEDULE & REASSIGN EXAMINER
# ---------------------------------------------------------
@admin_bp.route('/bookings')
@login_required
@admin_required
def bookings():
    search_q = request.args.get('q', '').strip()
    exam_filter = request.args.get('exam_id', '').strip()

    booking_query = Booking.query.join(User, Booking.student_id == User.id).join(
        ExaminationSlot, Booking.slot_id == ExaminationSlot.id
    )

    if exam_filter and exam_filter.isdigit():
        booking_query = booking_query.filter(ExaminationSlot.exam_id == int(exam_filter))

    if search_q:
        if search_q.isdigit():
            booking_query = booking_query.filter(
                or_(Booking.id == int(search_q), User.id == int(search_q))
            )
        else:
            booking_query = booking_query.filter(User.full_name.ilike(f'%{search_q}%'))

    all_bookings = booking_query.order_by(Booking.booking_date.desc()).all()
    all_slots = ExaminationSlot.query.order_by(ExaminationSlot.slot_date.desc()).all()
    all_exams = Examination.query.all()
    approved_examiners = User.query.filter_by(role='examiner', status='approved').all()

    return render_template(
        'admin/bookings.html',
        bookings=all_bookings,
        slots=all_slots,
        exams=all_exams,
        examiners=approved_examiners,
        search_q=search_q,
        exam_filter=exam_filter
    )


# Reschedule a student's booking to another slot of the same examination
@admin_bp.route('/bookings/reschedule/<int:booking_id>', methods=['POST'])
@login_required
@admin_required
def reschedule_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    new_slot_id = int(request.form.get('new_slot_id'))
    new_slot = ExaminationSlot.query.get_or_404(new_slot_id)
    old_slot = booking.slot

    if new_slot.id == old_slot.id:
        flash('Student is already in the selected slot.', 'warning')
        return redirect(url_for('admin.bookings'))

    if new_slot.available_seats <= 0:
        flash('Selected target slot is full.', 'danger')
        return redirect(url_for('admin.bookings'))

    # Restore seat in old slot
    old_slot.available_seats += 1
    if old_slot.status == 'Full' and old_slot.available_seats > 0:
        old_slot.status = 'Available'

    # Deduct seat in new slot
    booking.slot_id = new_slot.id
    new_slot.available_seats -= 1
    if new_slot.available_seats == 0:
        new_slot.status = 'Full'

    db.session.commit()
    flash(f'Booking #{booking.id} rescheduled to Slot #{new_slot.id}.', 'success')
    return redirect(url_for('admin.bookings'))


# Change assigned examiner for a specific slot in exceptional situations
@admin_bp.route('/slots/reassign/<int:slot_id>', methods=['POST'])
@login_required
@admin_required
def reassign_slot_examiner(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    new_examiner_id = int(request.form.get('examiner_id'))
    slot.examiner_id = new_examiner_id
    db.session.commit()
    flash(f'Examiner reassigned for Slot #{slot.id}.', 'success')
    return redirect(url_for('admin.bookings'))


# ---------------------------------------------------------
# 8. PROFILE EDIT PERMISSIONS (Control Examiner & Student Edit Options)
# ---------------------------------------------------------
@admin_bp.route('/profile-permissions', methods=['GET', 'POST'])
@login_required
@admin_required
def profile_permissions():
    examiner_perm = ProfilePermission.query.filter_by(role='examiner').first()
    student_perm = ProfilePermission.query.filter_by(role='student').first()

    if request.method == 'POST':
        # Examiner permissions
        examiner_perm.can_edit_name = 'examiner_name' in request.form
        examiner_perm.can_edit_email = 'examiner_email' in request.form
        examiner_perm.can_edit_phone = 'examiner_phone' in request.form
        examiner_perm.can_edit_department = 'examiner_dept' in request.form

        # Student permissions
        student_perm.can_edit_name = 'student_name' in request.form
        student_perm.can_edit_email = 'student_email' in request.form
        student_perm.can_edit_phone = 'student_phone' in request.form
        student_perm.can_edit_department = 'student_dept' in request.form

        db.session.commit()
        flash('Profile edit permissions updated for Examiners and Students.', 'success')
        return redirect(url_for('admin.profile_permissions'))

    return render_template(
        'admin/permissions.html',
        examiner_perm=examiner_perm,
        student_perm=student_perm
    )