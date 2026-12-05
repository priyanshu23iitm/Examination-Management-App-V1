from datetime import datetime
from flask_login import UserMixin
from models import db

# ---------------------------------------------------------
# 1. USER MODEL (Admin, Examiner, Student)
# ---------------------------------------------------------
class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin', 'examiner', 'student'
    phone = db.Column(db.String(20), nullable=True)
    department = db.Column(db.String(100), nullable=True)
    
    # Status: 'active' (for admin & students), 'pending' / 'approved' / 'deactivated' (for examiners)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    created_slots = db.relationship('ExaminationSlot', backref='examiner', lazy=True)
    student_bookings = db.relationship('Booking', backref='student', lazy=True)
    assigned_exams = db.relationship('Examination', backref='assigned_examiner', lazy=True)


# ---------------------------------------------------------
# 2. PROFILE EDIT PERMISSIONS (Controlled by Admin)
# ---------------------------------------------------------
class ProfilePermission(db.Model):
    __tablename__ = 'profile_permissions'

    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(20), unique=True, nullable=False)  # 'examiner' or 'student'
    can_edit_name = db.Column(db.Boolean, default=False)
    can_edit_email = db.Column(db.Boolean, default=False)
    can_edit_phone = db.Column(db.Boolean, default=False)
    can_edit_department = db.Column(db.Boolean, default=False)


# ---------------------------------------------------------
# 3. COURSE MODEL
# ---------------------------------------------------------
class Course(db.Model):
    __tablename__ = 'courses'

    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(30), unique=True, nullable=False)
    course_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='Active')  # 'Active', 'Inactive'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    examinations = db.relationship('Examination', backref='course', cascade='all, delete-orphan', lazy=True)


# ---------------------------------------------------------
# 4. EXAMINATION MODEL
# ---------------------------------------------------------
class Examination(db.Model):
    __tablename__ = 'examinations'

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # Primary assigned examiner
    
    exam_name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(50), nullable=False)  # Viva / Practical / Project Demo / Assessment
    duration_minutes = db.Column(db.Integer, nullable=False)
    max_marks = db.Column(db.Float, nullable=False)

    # Timelines
    slot_creation_start = db.Column(db.Date, nullable=False)
    slot_creation_end = db.Column(db.Date, nullable=False)
    slot_booking_start = db.Column(db.Date, nullable=False)
    slot_booking_end = db.Column(db.Date, nullable=False)

    # Status: 'Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed'
    status = db.Column(db.String(30), default='Draft')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    rubrics = db.relationship('ExaminationRubric', backref='examination', cascade='all, delete-orphan', lazy=True)
    slots = db.relationship('ExaminationSlot', backref='examination', cascade='all, delete-orphan', lazy=True)


# ---------------------------------------------------------
# 5. EXAMINATION RUBRIC MODEL
# ---------------------------------------------------------
class ExaminationRubric(db.Model):
    __tablename__ = 'examination_rubrics'

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('examinations.id'), nullable=False)
    criterion_name = db.Column(db.String(120), nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float, nullable=True)  # Optional percentage weightage
    description = db.Column(db.Text, nullable=True)


# ---------------------------------------------------------
# 6. EXAMINATION SLOT MODEL
# ---------------------------------------------------------
class ExaminationSlot(db.Model):
    __tablename__ = 'examination_slots'

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('examinations.id'), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    slot_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    
    max_capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    
    # Status: 'Available', 'Full', 'Cancelled', 'Completed'
    status = db.Column(db.String(20), default='Available')

    # Relationships
    bookings = db.relationship('Booking', backref='slot', cascade='all, delete-orphan', lazy=True)


# ---------------------------------------------------------
# 7. BOOKING MODEL
# ---------------------------------------------------------
class Booking(db.Model):
    __tablename__ = 'bookings'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('examination_slots.id'), nullable=False)
    
    booking_date = db.Column(db.DateTime, default=datetime.utcnow)
    # Status: 'Booked', 'Cancelled', 'Completed'
    status = db.Column(db.String(20), default='Booked')

    # Evaluation details stored once examiner grades the student
    total_marks_awarded = db.Column(db.Float, nullable=True)
    remarks = db.Column(db.Text, nullable=True)
    is_evaluated = db.Column(db.Boolean, default=False)

    # Relationships
    rubric_scores = db.relationship('RubricEvaluation', backref='booking', cascade='all, delete-orphan', lazy=True)


# ---------------------------------------------------------
# 8. RUBRIC-WISE EVALUATION MODEL
# ---------------------------------------------------------
class RubricEvaluation(db.Model):
    __tablename__ = 'rubric_evaluations'

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey('examination_rubrics.id'), nullable=False)
    marks_awarded = db.Column(db.Float, nullable=False)

    rubric = db.relationship('ExaminationRubric')