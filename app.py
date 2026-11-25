from datetime import datetime
from functools import wraps
from sqlalchemy import or_
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)
from werkzeug.security import generate_password_hash, check_password_hash
from models import (
    db, User, ExaminerProfile, Course,
    Examination, ExaminationRubric, ExaminationSlot, Booking
)

app = Flask(__name__)

app.config['SECRET_KEY'] = 'emp-dev-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///emp.db'

db.init_app(app)

# redirect by role
def redirect_to_dashboard(role):
    """Sends a logged-in user to the dashboard matching their role."""
    
    if role == 'Admin':
        return redirect(url_for('admin_dashboard'))
    elif role == 'Examiner':
        return redirect(url_for('examiner_dashboard'))
    
    return redirect(url_for('student_dashboard'))
    
# Role based access decorator
def role_required(allowed_role):
    """Decorator factory that restricts a route to a single user role."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('login'))

            if session.get('role') != allowed_role:
                flash('Access denied: You do not have permission to view that page.', 'danger')
                return redirect_to_dashboard(session.get('role'))

            return func(*args, **kwargs)
        return wrapper
    return decorator

# Authentication Routes

@app.route('/')
def home():
    if 'user_id' in session:
        return redirect_to_dashboard(session['role'])
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').strip()
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password, password):
            flash('Invalid email or password', 'danger')
            return redirect(url_for('login'))

        if user.role == 'Examiner':
            if not user.examiner_profile or user.examiner_profile.status != 'Approved':
                flash('Your examiner account is pending Admin approval.', 'warning')
                return redirect(url_for('login'))

        session['user_id'] = user.id
        session['user_name'] = user.name
        session['role'] = user.role

        return redirect_to_dashboard(user.role)
    return render_template('login.html')

@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        password = request.form.get('password')

        if User.query.filter_by(email = email).first():
            flash('An account with this email already exists. Please go to login page', 'danger')
            return redirect(url_for('login'))

        student = User(
            name = name,
            email = email,
            password = generate_password_hash(password),
            role = 'Student'
        )
        db.session.add(student)
        db.session.commit()

        flash('Student registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register_student.html')


@app.route('/register/examiner', methods=['GET','POST'])
def register_examiner():
    if request.method == 'POST':
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        password = request.form.get('password')
        department = request.form.get('department').strip()
        contact_details = request.form.get('contact_details').strip()

        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'danger')
            return redirect(url_for('login'))

        examiner_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role='Examiner'
        )

        db.session.add(examiner_user)
        db.session.flush()

        profile = ExaminerProfile(
            user_id=examiner_user.id,
            name=name,
            department=department,
            contact_details=contact_details,
            status='Pending'
        )

        db.session.add(profile)
        db.session.commit()

        flash('Examiner registered! Wait for Admin approval before logging in.', 'info')
        return redirect(url_for('login'))
    return render_template('register_examiner.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# role restricted dashboard

#admin dashboard and management
@app.route('/admin/dashboard')
@role_required('Admin')
def admin_dashboard():
    stats = {
        'courses': Course.query.count(),
        'examinations': Examination.query.count(),
        'examiners': ExaminerProfile.query.count(),
        'students': User.query.filter_by(role='Student').count(),
        'slots': ExaminationSlot.query.count(),
        'bookings': Booking.query.count()
    }
    return render_template('admin_dashboard.html', stats=stats)

#courses : create,view,edit,delete
@app.route('/admin/courses', methods=['GET','POST'])
@role_required('Admin')
def admin_courses():
    if request.method == 'POST':
        course_code = request.form.get('course_code').strip()
        course_name = request.form.get('course_name').strip()
        description = request.form.get('description', '').strip() # second value is default value
        status = request.form.get('status', 'Active').strip()

        if Course.query.filter_by(course_code=course_code).first():
            flash('A course with this code already exists.', 'danger')
            return redirect(url_for('admin_courses'))

        course = Course(
            course_code= course_code,
            course_name = course_name,
            description = description,
            status = status
        )
        db.session.add(course)
        db.session.commit()
        flash('Course created successfully.', 'success')
        return redirect(url_for('admin_courses'))
    
    courses = Course.query.all()
    return render_template('admin_courses.html', courses = courses)

@app.route('/admin/courses/<int:course_id>/edit', methods=['GET','POST'])
@role_required('Admin')
def admin_edit_course(course_id):
    course = db.get_or_404(Course, course_id)

    if request.method == 'POST':
        new_course_code = request.form.get('course_code').strip()
        duplicate = Course.query.filter_by(course_code = new_course_code).first()

        if duplicate or duplicate.id != course.id:
            flash('Another course already uses this course code.', 'danger')
            return redirect(url_for('admin_edit_course', course_id = course.id))

        course.course_code = new_course_code
        course.course_name = request.form.get('coures_name').strip()
        course.description = request.form.get('description', '').strip()
        course.status = request.form.get('status').strip()
        db.session.commit()

        flash('Course updated successfully.', 'success')
        return redirect(url_for('admin_courses'))
    
    return render_template('admin_edit_course.html', course=course)

@app.route('/admin/courses/<int:course_id>/delete', methods=['POST'])
@role_required('Admin')
def admin_delete_course(course_id):
    course = db.get_or_404(Course, course_id)

    if course.examinations:
        flash('Cannot delete course while examinations are linked to it. Remove those exams first.', 'warning')
        return redirect(url_for('admin_courses'))

    db.session.delete(course)
    db.session.commit()
    flash('Course deleted', 'info')
    return redirect(url_for('admin_courses'))

# Examinations adn timeline
@app.route('/admin/exams', methods=['GET', 'POST'])
@role_required('Admin')
def admin_exams():
    if request.method == 'POST':
        sc_start = datetime.strptime(request.form.get('slot_creation_start'), '%Y-%m-%d').date()
        sc_end = datetime.strptime(request.form.get('slot_creation_end'), '%Y-%m-%d').date()
        sb_start = datetime.strptime(request.form.get('slot_booking_start'), '%Y-%m-%d').date()
        sb_end = datetime.strptime(request.form.get('slot_booking_end'), '%Y-%m-%d').date()

        if sc_start > sc_end or sb_start > sb_end:
            flash('Start date cannot be after end date.', 'danger')
            return redirect(url_for('admin_exams'))

        exam = Examination(
            course_id = int(request.form.get('course_id')),
            exam_name = request.form.get('exam_name').strip(),
            exam_type=request.form.get('exam_type'),
            duration=int(request.form.get('duration')),
            max_marks=int(request.form.get('max_marks')),
            slot_creation_start=sc_start,
            slot_creation_end=sc_end,
            slot_booking_start=sb_start,
            slot_booking_end=sb_end,
            status=request.form.get('status', 'Draft')
        )
        db.session.add(exam)
        db.session.commit()

        flash('Examination created successfully', 'success')
        return redirect(url_for('admin_exams'))

    q = request.args.get('q', '').strip()
    view = request.args.get('view', 'all')

    query = Examination.query

    if q :
        if q.isdigit():
            query = query.filter(or_(Examination.id == int(q), Examination.exam_name.ilike(f'%{q}%')))
        else:
            query = query.filter(Examination.exam_name.ilike(f'%{q}%'))

    if view == 'historical':
        query = query.filter(Examination.status.in_(['Closed', 'Completed']))

    exams = query.all()
    courses = Course.query.all()

    return render_template('admin_exams.html', exams=exams, courses=courses, q=q, view=view)

@app.route('/admin/exams/<int:exam_id>/edit', methods=['GET', 'POST'])
@role_required('Admin')
def admin_edit_exam(exam_id):
    exam = db.get_or_404(Examination, exam_id)

    if request.method == 'POST':
        sc_start = datetime.strptime(request.form.get('slot_creation_start'), '%Y-%m-%d').date()
        sc_end = datetime.strptime(request.form.get('slot_creation_end'), '%Y-%m-%d').date()
        sb_start = datetime.strptime(request.form.get('slot_booking_start'), '%Y-%m-%d').date()
        sb_end = datetime.strptime(request.form.get('slot_booking_end'), '%Y-%m-%d').date()

        if sc_start > sc_end or sb_start > sb_end:
            flash('Start date cannot be after end date.', 'danger')
            return redirect(url_for('admin_edit_exam', exam_id=exam.id))

        exam.course_id = int(request.form.get('course_id'))
        exam.exam_name = request.form.get('exam_name').strip()
        exam.exam_type = request.form.get('exam_type')
        exam.duration = int(request.form.get('duration'))
        exam.max_marks = int(request.form.get('max_marks'))
        exam.slot_creation_start = sc_start
        exam.slot_creation_end = sc_end
        exam.slot_booking_start = sb_start
        exam.slot_booking_end = sb_end
        exam.status = request.form.get('status')
        db.session.commit()

        flash('Examination and timelines updated.', 'success')
        return redirect(url_for('admin_exams'))

    courses = Course.query.all()
    return render_template('admin_edit_exam.html', exam=exam, courses=courses)

@app.route('/admin/exams/<int:exam_id>/status', methods=['POST'])
@role_required('Admin')
def admin_exam_status(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    new_status = request.form.get('status')
    allowed_statuses = ['Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed']

    if new_status in allowed_statuses:
        exam.status = new_status
        db.session.commit()
        flash(f'"{exam.exam_name}" status changed to {new_status}.', 'success')
    return redirect(url_for('admin_exams'))

@app.route('/admin/exams/<int:exam_id>/delete', methods=['POST'])
@role_required('Admin')
def admin_delete_exam(exam_id):
    exam = db.get_or_404(Examination, exam_id)

    if exam.slots:
        flash('Cannot delete examination that already has slots created.', 'warning')
        return redirect(url_for('admin_exams'))

    for rubric in exam.rubrics:
        db.session.delete(rubric)

    db.session.delete(exam)
    db.session.commit()
    flash('Examination deleted.', 'info')
    return redirect(url_for('admin_exams'))


#exmaniation Rubrics
@app.route('/admin/exams/<int:exam_id>/rubrics', methods=['GET', 'POST'])
@role_required('Admin')
def admin_rubrics(exam_id):
    exam = db.get_or_404(Examination, exam_id)

    if request.method == 'POST':
        rubric = ExaminationRubric(
            examination_id=exam.id,
            criterion_name=request.form.get('criterion_name').strip(),
            max_marks=int(request.form.get('max_marks')),
            weightage=float(request.form.get('weightage')),
            description=request.form.get('description', '').strip()
        )
        db.session.add(rubric)
        db.session.commit()
        flash('Rubric criterion added.', 'success')
        return redirect(url_for('admin_rubrics', exam_id=exam.id))

    return render_template('admin_rubrics.html', exam=exam)


@app.route('/admin/rubrics/<int:rubric_id>/edit', methods=['GET', 'POST'])
@role_required('Admin')
def admin_edit_rubric(rubric_id):
    rubric = db.get_or_404(ExaminationRubric, rubric_id)

    if request.method == 'POST':
        rubric.criterion_name = request.form.get('criterion_name').strip()
        rubric.max_marks = int(request.form.get('max_marks'))
        rubric.weightage = float(request.form.get('weightage'))
        rubric.description = request.form.get('description', '').strip()
        db.session.commit()
        flash('Rubric criterion updated.', 'success')
        return redirect(url_for('admin_rubrics', exam_id=rubric.examination_id))

    return render_template('admin_edit_rubric.html', rubric=rubric)

@app.route('/admin/rubrics/<int:rubric_id>/delete', methods=['POST'])
@role_required('Admin')
def admin_delete_rubric(rubric_id):
    rubric = db.get_or_404(ExaminationRubric, rubric_id)
    exam_id = rubric.examination_id
    db.session.delete(rubric)
    db.session.commit()
    flash('Rubric criterion removed.', 'info')
    return redirect(url_for('admin_rubrics', exam_id=exam_id))

#examiners : add, view, search, approve, deactivate
@app.route('/admin/examiners', methods=['GET', 'POST'])
@role_required('Admin')
def admin_examiners():
    # Admin directly adding a new examiner (auto-approved since Admin added them)
    if request.method == 'POST':
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        password = request.form.get('password')
        department = request.form.get('department').strip()
        contact_details = request.form.get('contact_details').strip()

        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'danger')
            return redirect(url_for('admin_examiners'))

        examiner_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role='Examiner'
        )
        db.session.add(examiner_user)
        db.session.flush()

        profile = ExaminerProfile(
            user_id=examiner_user.id,
            name=name,
            department=department,
            contact_details=contact_details,
            status='Approved'
        )
        db.session.add(profile)
        db.session.commit()
        flash('Examiner added and approved.', 'success')
        return redirect(url_for('admin_examiners'))

    q = request.args.get('q', '').strip()
    query = ExaminerProfile.query
    if q:
        if q.isdigit():
            query = query.filter(or_(ExaminerProfile.id == int(q), ExaminerProfile.name.ilike(f'%{q}%')))
        else:
            query = query.filter(ExaminerProfile.name.ilike(f'%{q}%'))

    examiners = query.all()
    return render_template('admin_examiners.html', examiners=examiners, q=q)


@app.route('/admin/examiners/<int:profile_id>/status', methods=['POST'])
@role_required('Admin')
def admin_examiner_status(profile_id):
    profile = db.get_or_404(ExaminerProfile, profile_id)
    new_status = request.form.get('status')

    if new_status in ['Approved', 'Deactivated']:
        profile.status = new_status
        db.session.commit()
        flash(f'Examiner {profile.name} is now {new_status}.', 'success')
    return redirect(url_for('admin_examiners'))


# Student : view, search
@app.route('/admin/students')
@role_required('Admin')
def admin_students():
    q = request.args.get('q', '').strip()
    query = User.query.filter_by(role='Student')

    if q:
        if q.isdigit():
            query = query.filter(or_(User.id == int(q), User.name.ilike(f'%{q}%')))
        else:
            query = query.filter(User.name.ilike(f'%{q}%'))

    students = query.all()
    return render_template('admin_students.html', students=students, q=q)

# Examinatin slots : view and reassign examiner

@app.route('/admin/slots')
@role_required('Admin')
def admin_slots():
    slots = ExaminationSlot.query.all()
    approved_examiners = ExaminerProfile.query.filter_by(status='Approved').all()
    return render_template('admin_slots.html', slots=slots, approved_examiners=approved_examiners)

@app.route('/admin/slots/<int:slot_id>/change-examiner', methods=['POST'])
@role_required('Admin')
def admin_change_slot_examiner(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)
    
    new_examiner_id = int(request.form.get('examiner_id'))
    new_examiner = db.get_or_404(ExaminerProfile, new_examiner_id)

    if new_examiner.status != 'Approved':
        flash('Only an Approved examiner can be assigned to a slot.', 'danger')
        return redirect(url_for('admin_slots'))

    slot.examiner_id = new_examiner.id
    db.session.commit()
    flash(f'Slot #{slot.id} reassigned to {new_examiner.name}.', 'success')
    return redirect(url_for('admin_slots'))

# Booking : view, search, historical, reschedule

@app.route('/admin/bookings')
@role_required('Admin')
def admin_bookings():
    q = request.args.get('q', '').strip()
    view = request.args.get('view', 'all')

    query = Booking.query.join(User, Booking.student_id == User.id)

    if q:
        if q.isdigit():
            query = query.filter(or_(Booking.id == int(q), User.name.ilike(f'%{q}%')))
        else:
            query = query.filter(User.name.ilike(f'%{q}%'))

    if view == 'historical':
        query = query.filter(Booking.status.in_(['Completed', 'Cancelled']))

    bookings = query.all()
    all_slots = ExaminationSlot.query.all()
    return render_template('admin_bookings.html', bookings=bookings, all_slots=all_slots, q=q, view=view)

@app.route('/admin/bookings/<int:booking_id>/reschedule', methods=['POST'])
@role_required('Admin')
def admin_reschedule_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    old_slot = booking.slot
    new_slot_id = int(request.form.get('new_slot_id'))
    new_slot = db.get_or_404(ExaminationSlot, new_slot_id)

    if new_slot.id == old_slot.id:
        flash('Booking is already in that slot.', 'warning')
        return redirect(url_for('admin_bookings'))

    if new_slot.available_seats <= 0 or new_slot.status != 'Available':
        flash('Selected slot has no available seats.', 'danger')
        return redirect(url_for('admin_bookings'))

    old_slot.available_seats += 1
    if old_slot.status == 'Full':
        old_slot.status = 'Available'

    new_slot.available_seats -= 1
    if new_slot.available_seats == 0:
        new_slot.status = 'Full'

    booking.slot_id = new_slot.id
    booking.status = 'Booked'
    db.session.commit()

    flash(f'Booking #{booking.id} rescheduled from Slot #{old_slot.id} to Slot #{new_slot.id}.', 'success')
    return redirect(url_for('admin_bookings'))


    
@app.route('/examiner/dashboard')
@role_required('Examiner')
def examiner_dashboard():
    return render_template('examiner_dashboard.html')


@app.route('/student/dashboard')
@role_required('Student')
def student_dashboard():
    return render_template('student_dashboard.html')


if __name__ == '__main__':
    app.run(debug=True)


        
