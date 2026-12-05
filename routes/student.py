from datetime import date
from functools import wraps
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from sqlalchemy import or_

from models import db
from models.models import Course, Examination, ExaminationSlot, Booking

student_bp = Blueprint('student', __name__)


# Decorator to ensure only Students can access these routes
def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'student':
            flash('Access denied. Student login required.', 'danger')
            return redirect(url_for('auth.index'))
        return f(*args, **kwargs)
    return decorated_function


# Helper: Check if student booking is currently open for an exam
def is_booking_open(exam):
    today = date.today()
    if exam.status == 'Booking Open':
        return True
    if exam.status not in ['Closed', 'Completed'] and (exam.slot_booking_start <= today <= exam.slot_booking_end):
        return True
    return False


# ---------------------------------------------------------
# 1. STUDENT DASHBOARD (Available Slots, Upcoming, Results)
# ---------------------------------------------------------
@student_bp.route('/dashboard')
@login_required
@student_required
def dashboard():
    available_exams = Examination.query.filter(
        Examination.status.in_(['Booking Open', 'Slot Creation', 'Draft'])
    ).order_by(Examination.id.desc()).all()

    available_slots = ExaminationSlot.query.filter(
        ExaminationSlot.available_seats > 0,
        ExaminationSlot.status == 'Available'
    ).order_by(ExaminationSlot.slot_date.asc()).limit(8).all()

    my_bookings = Booking.query.filter_by(student_id=current_user.id).order_by(
        Booking.booking_date.desc()
    ).all()

    active_bookings = [b for b in my_bookings if b.status == 'Booked']
    published_results = [b for b in my_bookings if b.is_evaluated]

    return render_template(
        'student/dashboard.html',
        available_exams=available_exams,
        available_slots=available_slots,
        active_bookings=active_bookings,
        published_results=published_results,
        is_booking_open=is_booking_open
    )


# ---------------------------------------------------------
# 2. BROWSE, SEARCH & FILTER EXAMINATIONS + BOOK SLOTS
# ---------------------------------------------------------
@student_bp.route('/exams')
@login_required
@student_required
def browse_exams():
    search_q = request.args.get('q', '').strip()
    exam_type = request.args.get('exam_type', '').strip()
    course_id = request.args.get('course_id', type=int)

    query = Examination.query
    if search_q:
        query = query.filter(Examination.exam_name.ilike(f'%{search_q}%'))
    if exam_type:
        query = query.filter_by(exam_type=exam_type)
    if course_id:
        query = query.filter_by(course_id=course_id)

    exams = query.order_by(Examination.id.desc()).all()
    courses = Course.query.filter_by(status='Active').all()

    return render_template(
        'student/exams.html',
        exams=exams,
        courses=courses,
        search_q=search_q,
        exam_type=exam_type,
        course_id=course_id,
        is_booking_open=is_booking_open
    )


# Exam Details & Slot Booking View (Like Trek Details & Booking Page)
@student_bp.route('/exams/<int:exam_id>')
@login_required
@student_required
def exam_details(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    slots = ExaminationSlot.query.filter_by(exam_id=exam.id).order_by(
        ExaminationSlot.slot_date.asc(), ExaminationSlot.start_time.asc()
    ).all()

    # Check if student already has an active booking for this examination
    existing_booking = Booking.query.join(ExaminationSlot).filter(
        Booking.student_id == current_user.id,
        Booking.status.in_(['Booked', 'Completed']),
        ExaminationSlot.exam_id == exam.id
    ).first()

    return render_template(
        'student/exam_details.html',
        exam=exam,
        slots=slots,
        existing_booking=existing_booking,
        booking_open=is_booking_open(exam)
    )


# Book a Slot (With Overbooking & Duplicate Booking Prevention)
@student_bp.route('/book-slot/<int:slot_id>', methods=['POST'])
@login_required
@student_required
def book_slot(slot_id):
    slot = ExaminationSlot.query.get_or_404(slot_id)
    exam = slot.examination

    # 1. Check if booking window is open
    if not is_booking_open(exam):
        flash('Slot booking is not currently open for this examination.', 'danger')
        return redirect(url_for('student.exam_details', exam_id=exam.id))

    # 2. Prevent duplicate booking for the same examination
    duplicate = Booking.query.join(ExaminationSlot).filter(
        Booking.student_id == current_user.id,
        Booking.status.in_(['Booked', 'Completed']),
        ExaminationSlot.exam_id == exam.id
    ).first()
    if duplicate:
        flash('You already have an active or completed booking for this examination.', 'warning')
        return redirect(url_for('student.exam_details', exam_id=exam.id))

    # 3. Prevent overbooking beyond slot capacity
    if slot.available_seats <= 0 or slot.status != 'Available':
        flash('Sorry, this slot is already full.', 'danger')
        return redirect(url_for('student.exam_details', exam_id=exam.id))

    # Deduct seat and auto-close slot if capacity is reached
    slot.available_seats -= 1
    if slot.available_seats == 0:
        slot.status = 'Full'

    new_booking = Booking(
        student_id=current_user.id,
        slot_id=slot.id,
        status='Booked'
    )
    db.session.add(new_booking)
    db.session.commit()

    flash(f'Slot booked successfully for "{exam.exam_name}" on {slot.slot_date.strftime("%d %b %Y")}!', 'success')
    return redirect(url_for('student.my_bookings'))


# ---------------------------------------------------------
# 3. MY BOOKINGS & CANCEL BOOKING BEFORE DEADLINE
# ---------------------------------------------------------
@student_bp.route('/my-bookings')
@login_required
@student_required
def my_bookings():
    bookings = Booking.query.filter_by(student_id=current_user.id).order_by(
        Booking.booking_date.desc()
    ).all()
    return render_template(
        'student/bookings.html',
        bookings=bookings,
        is_booking_open=is_booking_open
    )


@student_bp.route('/cancel-booking/<int:booking_id>', methods=['POST'])
@login_required
@student_required
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.student_id != current_user.id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('student.my_bookings'))

    if booking.status != 'Booked':
        flash('Only active bookings can be cancelled.', 'warning')
        return redirect(url_for('student.my_bookings'))

    exam = booking.slot.examination
    if not is_booking_open(exam):
        flash('Cancellation deadline has passed for this examination.', 'danger')
        return redirect(url_for('student.my_bookings'))

    # Mark booking as Cancelled (preserves complete booking history for the student)
    booking.status = 'Cancelled'

    # Restore available seat in the slot
    slot = booking.slot
    slot.available_seats += 1
    if slot.status == 'Full' and slot.available_seats > 0:
        slot.status = 'Available'

    db.session.commit()
    flash('Your booking has been cancelled and the seat was released.', 'info')
    return redirect(url_for('student.my_bookings'))


# ---------------------------------------------------------
# 4. EXAMINATION HISTORY, PUBLISHED RESULTS & FEEDBACK
# ---------------------------------------------------------
@student_bp.route('/history')
@login_required
@student_required
def exam_history():
    bookings = Booking.query.filter_by(student_id=current_user.id).order_by(
        Booking.booking_date.desc()
    ).all()
    return render_template('student/history.html', bookings=bookings)