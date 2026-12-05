# Examination Management APP - V1

A role-based web application built with **Flask**, **Jinja2**, **Bootstrap 5**, and **SQLite** to streamline academic examination scheduling, faculty slot creation, student slot booking, and rubric-based evaluations without relying on spreadsheets or manual coordination.

---

## Key Features

### 1. Role-Based Access & Authentication

- **Pre-seeded Administrator (`priyanshu@gmail.com`)**: Automatically created programmatically on first startup (no public Admin registration).
- **Examiner (Faculty) Self-Registration & Approval**: Faculty members can register with their department and contact details, requiring Admin approval before accessing their dashboard.
- **Student Self-Registration & Account Control**: Students register directly and can be activated or deactivated by the Admin at any time.
- **Top-Right Profile Dropdown (All Roles)**:
  - **Check Profile**: View complete registration details (excluding password).
  - **Edit Profile**: Permission-controlled profile editing governed by Admin settings, plus password management.
  - **Change Password**: Enforces current password verification and new password confirmation matching.

### 2. Administrator Functionalities

- **Dashboard Overview**: Real-time KPI summary cards for total courses, examinations, examiners, students, slots, and bookings, plus pending examiner requests and recent bookings.
- **Course Management**: Create, edit, search, activate/deactivate, and remove courses.
- **Examination & Timeline Management**: Create and edit examinations (`Viva`, `Practical`, `Project Demo`, `Assessment`), assign primary examiners, configure slot creation and booking date windows, and toggle exam states (`Draft`, `Slot Creation`, `Booking Open`, `Closed`, `Completed`).
- **Evaluation Rubrics**: Define structured evaluation criteria, maximum marks, weightages, and descriptions per examination.
- **Examiner & Student Administration**: Add, approve, activate, or deactivate examiners and students, with search and status filters.
- **Slots & Bookings Oversight**: View all slots and bookings, reschedule student bookings across available slots, and reassign examiners in exceptional situations.
- **Profile Edit Permissions**: Granular toggles controlling whether Examiners and Students can edit their name, email, phone number, or department.

### 3. Examiner Functionalities

- **Examiner Dashboard**: Displays assigned examinations, created slots, total booked students, and pending evaluations.
- **Slot Creation & Management**: Create time slots with date, start/end times, and maximum student capacity during active slot creation windows; edit or remove slots before student booking opens.
- **Rubric-Based Evaluation**: View students booked into their own slots, award criterion-wise marks against defined rubrics, submit feedback remarks, and mark evaluations as completed.

### 4. Student Functionalities

- **Student Dashboard**: Displays available examinations, open slots, upcoming booked exams, and published results.
- **Browse, Search & Filter**: Filter examinations by course, examination type, or keyword and inspect evaluation rubrics before booking.
- **Slot Booking & Cancellation**: Book available slots with automatic capacity tracking (auto-closes full slots), duplicate-booking prevention per exam, and cancellation prior to the booking deadline.
- **Examination History & Results**: View complete booking history, rubric-wise score breakdowns, and examiner remarks.

---

## Technology Stack

- **Backend**: Python 3, Flask, Flask-SQLAlchemy, Flask-Login, Werkzeug Security
- **Frontend**: Jinja2 Templates, HTML5, CSS3, Bootstrap 5, Bootstrap Icons
- **Database**: SQLite (`instance/emp.db`, created programmatically via SQLAlchemy models)
- **Architecture**: Pure server-side MVC / Blueprint architecture (`auth`, `admin`, `examiner`, `student`) without external REST APIs or core JavaScript dependencies.

---

## Project Folder Structure

```text
Examination Management App - V1/
├── app.py                  # Application factory, DB initialization, and Admin seeding (Port 7777)
├── config.py               # Configuration settings and SQLite database URI
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
├── instance/
│   └── emp.db              # Auto-generated SQLite database
├── models/
│   ├── __init__.py         # SQLAlchemy instance initialization
│   └── models.py           # Database models (User, Course, Examination, Rubric, Slot, Booking, etc.)
├── routes/
│   ├── __init__.py         # Routes package initializer
│   ├── auth.py             # Authentication, profile view/edit, and password update routes
│   ├── admin.py            # Admin dashboard, CRUD, approvals, rescheduling, and permissions
│   ├── examiner.py         # Examiner dashboard, slot management, and rubric evaluation
│   └── student.py          # Student dashboard, exam browsing, slot booking, and results
├── static/
│   ├── css/
│   │   └── style.css       # Custom topbar, sidebar, KPI cards, and responsive styling
│   ├── images/             # Static image assets
│   └── js/                 # Optional UI scripts
└── templates/
    ├── base.html           # Master layout with top horizontal bar and role-based sidebar
    ├── index.html          # Public landing page
    ├── login.html          # User login page
    ├── register.html       # Student & Examiner registration page
    ├── profile_view.html   # Read-only user profile page
    ├── profile_edit.html   # Permission-controlled profile edit page
    ├── change_password.html# Password update form with validation
    ├── admin/              # Admin templates (dashboard, courses, examinations, rubrics, examiners, students, bookings, permissions)
    ├── examiner/           # Examiner templates (dashboard, assigned_exams, slots, slot_edit, booked_students, evaluate)
    └── student/            # Student templates (dashboard, exams, exam_details, bookings, history)
```

---

## Database Schema Overview

1. **`users`**: Stores Admin, Examiner, and Student accounts, roles, contact info, department, and approval/active status.
2. **`profile_permissions`**: Controls field-level profile edit permissions for `examiner` and `student` roles.
3. **`courses`**: Academic courses (`course_code`, `course_name`, `description`, `status`).
4. **`examinations`**: Exam definitions linked to courses and assigned examiners, including duration, max marks, and slot creation/booking timelines.
5. **`examination_rubrics`**: Criterion-wise grading structure (`criterion_name`, `max_marks`, `weightage`, `description`) per examination.
6. **`examination_slots`**: Date, start/end time, max capacity, available seats, and status (`Available`, `Full`, `Cancelled`, `Completed`).
7. **`bookings`**: Student slot reservations (`Booked`, `Cancelled`, `Completed`), total awarded marks, evaluation status, and examiner remarks.
8. **`rubric_evaluations`**: Stores individual marks awarded per rubric criterion for each evaluated booking.

---

## Setup & Local Installation

1. **Navigate to the project directory**:

   ```bash
   cd "Examination Management App - V1"
   ```

2. **Create and activate a virtual environment**:
   - **Windows (PowerShell)**:
     ```powershell
     python -m venv venv
     . env\Scripts\Activate.ps1
     ```
   - **macOS / Linux**:
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install required dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

   _(Core packages: `Flask`, `Flask-SQLAlchemy`, `Flask-Login`, `Werkzeug`)_

4. **Run the application**:

   ```bash
   python app.py
   ```

5. **Open in your browser**:
   Navigate to `http://127.0.0.1:7777`

---

## Default Administrator Credentials

On first launch, `app.py` programmatically creates `instance/emp.db` and seeds the default Admin account:

- **Name**: `Priyanshu Ranjan`
- **Email**: `priyanshu@gmail.com`
- **Password**: `Priyanshu@123`
