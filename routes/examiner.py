from datetime import datetime, date
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from sqlalchemy import or_

from models import db
from models.models import (
    Examination, ExaminationRubric, ExaminationSlot,
    Booking, RubricEvaluation
)

examiner_bp = Blueprint('examiner', __name__)


# Decorator to ensure only Approved Examiners can access these routes
def examiner_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'examiner':
            flash('Access denied. Examiner login required.', 'danger')
            return redirect(url_for('auth.index'))
        if current_user.status != 'approved':
            flash('Your account requires Admin approval to access the dashboard.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


# Helper: Check if slot creation is currently allowed for an exam
def can_create_slots(exam):
    today = date.today()
    # Allowed if Admin explicitly set status to 'Slot Creation' OR today is within slot creation dates
    if exam.status == 'Slot Creation':
        return True
    if exam.status == 'Draft' and (exam.slot_creation_start <= today <= exam.slot_creation_end):
        return True
    return False


# Helper: Check if slot editing/removal is allowed (before booking starts)
def can_modify_slot(exam):
    today = date.today()
    if exam.status in ['Booking Open', 'Closed', 'Completed']:
        return False
    if today >= exam.slot_booking_start:
        return False
    return True


# ---------------------------------------------------------
# 1. EXAMINER DASHBOARD (KPIs & Quick Overview)
# ---------------------------------------------------------
@examiner_bp.route('/dashboard')
@login_required
@examiner_required
def dashboard():
    # Exams assigned specifically to this examiner or open to all approved examiners
    assigned_exams = Examination.query.filter(
        or_(Examination.examiner_id == current_user.id, Examination.examiner_id.is_(None))
    ).order_by(Examination.id.desc()).all()

    my_slots = ExaminationSlot.query.filter_by(examiner_id=current_user.id).order_by(
        ExaminationSlot.slot_date.asc(), ExaminationSlot.start_time.asc()
    ).all()

    slot_ids = [s.id for s in my_slots]
    if slot_ids:
        my_bookings = Booking.query.filter(
            Booking.slot_id.in_(slot_ids),
            Booking.status != 'Cancelled'
        ).all()
    else:
        my_bookings = []

    booked_count = len(my_bookings)
    pending_evaluations = sum(1 for b in my_bookings if not b.is_evaluated)

    return render_template(
        'examiner/dashboard.html',
        assigned_exams=assigned_exams,
        my_slots=my_slots,
        my_bookings=my_bookings[:8],
        total_assigned=len(assigned_exams),
        total_slots=len(my_slots),
        booked_count=booked_count,
        pending_evaluations=pending_evaluations
    )


# ---------------------------------------------------------
# 2. ASSIGNED EXAMINATIONS LIST
# ---------------------------------------------------------
@examiner_bp.route('/assigned-exams')
@login_required
@examiner_required
def assigned_exams():
    search_q = request.args.get('q', '').strip()
    query = Examination.query.filter(
        or_(Examination.examiner_id == current_user.id, Examination.examiner_id.is_(None))
    )

    if search_q:
        query = query.filter(Examination.exam_name.ilike(f'%{search_q}%'))

    exams = query.order_by(Examination.id.desc()).all()
    return render_template(
        'examiner/assigned_exams.html',
        exams=exams,
        search_q=search_q,
        can_create_slots=can_create_slots
    )


# ---------------------------------------------------------
# 3. CREATE, UPDATE & REMOVE EXAMINATION SLOTS
# ---------------------------------------------------------
@examiner_bp.route('/slots', methods=['GET', 'POST'])
@login_required
@examiner_required
def manage_slots():
    assigned_exams = Examination.query.filter(
        or_(Examination.examiner_id == current_user.id, Examination.examiner_id.is_(None))
    ).all()

    if request.method == 'POST':
        exam_id = int(request.form.get('exam_id'))
        exam = Examination.query.get_or_404(exam_id)

        if not can_create_slots(exam):
            flash('Slot creation is not open for this examination right now.', 'danger')
            return redirect(url_for('examiner.manage_slots'))

        slot_date = datetime.strptime(request.form.get('slot_date'), '%Y-%m-%d').date()
        start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
        end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
        max_capacity = int(request.form.get('max_capacity', 1))

        if end_time <= start_time:
            flash('End time must be after start time.', 'danger')
            return redirect(url_for('examiner.manage_slots'))

        if max_capacity < 1:
            flash('Maximum student capacity must be at least 1.', 'danger')
            return redirect(url_for('examiner.manage_slots'))

        new_slot = ExaminationSlot(
            exam_id=exam.id,
            examiner_id=current_user.id,
            slot_date=slot_date,
            start_time=start_time,
            end_time=end_time,
            max_capacity=max_capacity,
            available_seats=max_capacity,
            status='Available'
        )
        db.session.add(new_slot)
        db.session.commit()
        flash('Examination slot created successfully.', 'success')
        return redirect(url_for('examiner.manage_slots'))

    selected_exam_id = request.args.get('exam_id', type=int)
    my_slots = ExaminationSlot.query.filter_by(examiner_id=current_user.id).order_by(
        ExaminationSlot.slot_date.desc(), ExaminationSlot.start_time.asc()
    ).all()

    return render_template(
        'examiner/slots.html',
        assigned_exams=assigned_exams,
        my_slots=my_slots,
        selected_exam_id=selected_exam_id,
        can_create_slots=can_create_slots,
        can_modify_slot=can_modify_slot
    )


@examiner_bp.route('/slots/edit/<int:slot_id>', methods=['GET', 'POST'])
@login_required
@examiner_required
def edit_slot(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)

    # Ensure examiner owns this slot
    if slot.examiner_id != current_user.id:
        flash('You can only edit your own slots.', 'danger')
        return redirect(url_for('examiner.manage_slots'))

    if not can_modify_slot(slot.examination):
        flash('Cannot modify slot after student booking has started.', 'warning')
        return redirect(url_for('examiner.manage_slots'))

    if request.method == 'POST':
        slot.slot_date = datetime.strptime(request.form.get('slot_date'), '%Y-%m-%d').date()
        slot.start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
        slot.end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
        new_capacity = int(request.form.get('max_capacity', 1))

        booked_already = slot.max_capacity - slot.available_seats
        if new_capacity < booked_already:
            flash(f'Capacity cannot be less than already booked seats ({booked_already}).', 'danger')
            return redirect(url_for('examiner.edit_slot', slot_id=slot.id))

        slot.max_capacity = new_capacity
        slot.available_seats = new_capacity - booked_already
        slot.status = 'Full' if slot.available_seats == 0 else 'Available'

        db.session.commit()
        flash('Slot updated successfully.', 'success')
        return redirect(url_for('examiner.manage_slots'))

    return render_template('examiner/slot_edit.html', slot=slot)


@examiner_bp.route('/slots/delete/<int:slot_id>', methods=['POST'])
@login_required
@examiner_required
def delete_slot(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)

    if slot.examiner_id != current_user.id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('examiner.manage_slots'))

    if not can_modify_slot(slot.examination):
        flash('Cannot remove slot once student booking has started.', 'warning')
        return redirect(url_for('examiner.manage_slots'))

    db.session.delete(slot)
    db.session.commit()
    flash('Slot removed successfully.', 'info')
    return redirect(url_for('examiner.manage_slots'))


# ---------------------------------------------------------
# 4. VIEW BOOKED STUDENTS & EVALUATE WITH RUBRICS
# ---------------------------------------------------------
@examiner_bp.route('/booked-students')
@login_required
@examiner_required
def booked_students():
    my_slots = ExaminationSlot.query.filter_by(examiner_id=current_user.id).all()
    slot_ids = [s.id for s in my_slots]

    if slot_ids:
        bookings = Booking.query.filter(
            Booking.slot_id.in_(slot_ids),
            Booking.status != 'Cancelled'
        ).order_by(Booking.booking_date.desc()).all()
    else:
        bookings = []

    return render_template('examiner/booked_students.html', bookings=bookings)


@examiner_bp.route('/evaluate/<int:booking_id>', methods=['GET', 'POST'])
@login_required
@examiner_required
def evaluate_student(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    # Core Requirement: Ensure examiners can evaluate ONLY students booked into their own slots
    if booking.slot.examiner_id != current_user.id:
        flash('Access denied. You can only evaluate students booked in your own slots.', 'danger')
        return redirect(url_for('examiner.booked_students'))

    exam = booking.slot.examination
    rubrics = ExaminationRubric.query.filter_by(exam_id=exam.id).all()

    # Map existing rubric scores if already evaluated
    existing_scores = {
        re.rubric_id: re.marks_awarded for re in booking.rubric_scores
    }

    if request.method == 'POST':
        remarks = request.form.get('remarks', '').strip()
        total_awarded = 0.0

        # Clear old rubric evaluations if re-evaluating
        RubricEvaluation.query.filter_by(booking_id=booking.id).delete()

        if rubrics:
            for r in rubrics:
                raw_val = request.form.get(f'rubric_{r.id}', '0')
                awarded = float(raw_val) if raw_val else 0.0

                if awarded < 0 or awarded > r.max_marks:
                    flash(f'Marks for "{r.criterion_name}" must be between 0 and {r.max_marks}.', 'danger')
                    return redirect(url_for('examiner.evaluate_student', booking_id=booking.id))

                total_awarded += awarded
                rubric_eval = RubricEvaluation(
                    booking_id=booking.id,
                    rubric_id=r.id,
                    marks_awarded=awarded
                )
                db.session.add(rubric_eval)
        else:
            # Fallback if Admin hasn't created rubrics yet: direct total marks input
            direct_marks = float(request.form.get('direct_marks', 0))
            if direct_marks < 0 or direct_marks > exam.max_marks:
                flash(f'Marks must be between 0 and {exam.max_marks}.', 'danger')
                return redirect(url_for('examiner.evaluate_student', booking_id=booking.id))
            total_awarded = direct_marks

        booking.total_marks_awarded = total_awarded
        booking.remarks = remarks
        booking.is_evaluated = True
        booking.status = 'Completed'

        db.session.commit()
        flash(f'Evaluation submitted for {booking.student.full_name} (Total: {total_awarded}).', 'success')
        return redirect(url_for('examiner.booked_students'))

    return render_template(
        'examiner/evaluate.html',
        booking=booking,
        exam=exam,
        rubrics=rubrics,
        existing_scores=existing_scores
    )