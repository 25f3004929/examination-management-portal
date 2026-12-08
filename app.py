from datetime import datetime, date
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
    Examination, ExaminationRubric, ExaminationSlot, Booking,
    Evaluation
)

app = Flask(__name__)

app.config['SECRET_KEY'] = 'emp-dev-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///emp.db'

# configuring auto reload on the browser to se live updates
# app.config['TEMPLATES_AUTO_RELOAD'] = True
# app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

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

# region AUTHENTICATION ROUTES 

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

# endregion

# role restricted dashboard

# region ADMIN 

#-----------admin dashboard and management--------------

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

#course view and create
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

#course edit
@app.route('/admin/courses/<int:course_id>/edit', methods=['GET','POST'])
@role_required('Admin')
def admin_edit_course(course_id):
    course = db.get_or_404(Course, course_id)

    if request.method == 'POST':
        new_course_code = request.form.get('course_code').strip()
        duplicate = Course.query.filter_by(course_code = new_course_code).first()

        if duplicate and duplicate.id != course.id:
            flash('Another course already uses this course code.', 'danger')
            return redirect(url_for('admin_edit_course', course_id = course.id))

        course.course_code = new_course_code
        course.course_name = request.form.get('course_name').strip()
        course.description = request.form.get('description', '').strip()
        course.status = request.form.get('status').strip()
        db.session.commit()

        flash('Course updated successfully.', 'success')
        return redirect(url_for('admin_courses'))
    
    return render_template('admin_edit_course.html', course=course)

#course delete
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

#exam view and create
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

#exam edit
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

# exam status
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

#exam delete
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

#rubrics view and create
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

#rubric edit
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

#rubric delete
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

# view ,create and search examiner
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

# examiner status : approve, deactivate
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

# booking view and search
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

# booking reschedule
@app.route('/admin/bookings/<int:booking_id>/reschedule', methods=['POST'])
@role_required('Admin')
def admin_reschedule_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.status != 'Booked':
        flash('Only active (Booked) bookings can be rescheduled.', 'warning')
        return redirect(url_for('admin_bookings'))

    old_slot = booking.slot
    new_slot_id = int(request.form.get('new_slot_id'))
    new_slot = db.get_or_404(ExaminationSlot, new_slot_id)


    if new_slot.examination_id != old_slot.examination_id:
        flash('Booking can only be rescheduled to another slot of the same examination.', 'danger')
        return redirect(url_for('admin_bookings'))

    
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


# admin view of evaluation marks & remarks for a completed booking
@app.route('/admin/bookings/<int:booking_id>/evaluation')
@role_required('Admin')
def admin_booking_evaluation(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.status != 'Completed':
        flash('This booking has not been evaluated yet.', 'info')
        return redirect(url_for('admin_bookings'))

    total_marks = sum(ev.marks_obtained for ev in booking.evaluations)
    return render_template('admin_booking_evaluation.html', booking=booking, total_marks=total_marks)


# Admin view of complete examination & boking history for one specific student
@app.route('/admin/students/<int:student_id>/history')
@role_required('Admin')
def admin_student_history(student_id):

    student = db.get_or_404(User, student_id)

    if student.role != 'Student':
        flash('Selected user is not a student.', 'warning')
        return redirect(url_for('admin_students'))

    bookings = (
        Booking.query
        .join(ExaminationSlot, Booking.slot_id == ExaminationSlot.id)
        .filter(Booking.student_id == student.id)
        .order_by(ExaminationSlot.date.desc(), ExaminationSlot.start_time.desc())
        .all()
    )

    marks_map = {
        b.id: sum(ev.marks_obtained for ev in b.evaluations)
        for b in bookings
    }

    return render_template(
        'admin_student_history.html',
        student=student,
        bookings=bookings,
        marks_map=marks_map
    )

# endregion


# region EXAMINER 


#--------------- Examiner Dashboard Management -------------------

def get_approved_examiner():
    profile = ExaminerProfile.query.filter_by(user_id = session.get('user_id')).first()
    if not profile or profile.status != 'Approved':
        return None
    return profile

@app.route('/examiner/dashboard')
@role_required('Examiner')
def examiner_dashboard():
    profile = get_approved_examiner()

    if not profile:
        session.clear()
        flash('Your examiner account is not approved or has been deactivated.', 'danger')
        return redirect(url_for('login'))

    assigned_exams = Examination.query.filter(Examination.status != 'Draft').all()
    my_slots = ExaminationSlot.query.filter_by(examiner_id = profile.id).all()

    slot_ids = [s.id for s in my_slots]

    if slot_ids:
        booked_count = Booking.query.filter(
            Booking.slot_id.in_(slot_ids),
            Booking.status.in_(['Booked', 'Completed'])
        ).count()

        pending_evaluations = Booking.query.filter(
            Booking.slot_id.in_(slot_ids),
            Booking.status == 'Booked'
        ).count()
    else:
        booked_count = 0
        pending_evaluations = 0

    stats = {
        'assigned_exams': len(assigned_exams),
        'created_slots': len(my_slots),
        'students_booked': booked_count,
        'pending_evaluations': pending_evaluations
    }
    
    return render_template(
        'examiner_dashboard.html',
        stats=stats,
        assigned_exams=assigned_exams,
        today=date.today()
    )

# Update Examiner Profile
@app.route('/examiner/profile', methods=['GET', 'POST'])
@role_required('Examiner')
def examiner_profile():
    profile = get_approved_examiner()
    if not profile:
        session.clear()
        flash('Access denied: Account not approved.', 'danger')
        return redirect(url_for('login'))

    if request.method == 'POST':
        new_name = request.form.get('name').strip()

        profile.name = new_name
        profile.department = request.form.get('department').strip()
        profile.contact_details = request.form.get('contact_details').strip()

        profile.user.name = new_name
        session['user_name'] = new_name

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('examiner_profile'))

    return render_template('examiner_profile.html', profile=profile)

# create and view examination slots
@app.route('/examiner/slots', methods=['GET', 'POST'])
@role_required('Examiner')
def examiner_slots():
    profile = get_approved_examiner()
    if not profile:
        session.clear()
        flash('Access denied: Account not approved.', 'danger')
        return redirect(url_for('login'))

    today = date.today()

    if request.method == 'POST':
        exam_id = int(request.form.get('examination_id'))
        exam = db.get_or_404(Examination, exam_id)

        if exam.status != 'Slot Creation' or not (exam.slot_creation_start <= today <= exam.slot_creation_end):
            flash('Slot creation is currently closed for this examination.', 'danger')
            return redirect(url_for('examiner_slots'))

        slot_date = datetime.strptime(request.form.get('date'), '%Y-%m-%d').date()

        start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
        end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
        max_capacity = int(request.form.get('max_capacity'))

        if start_time >= end_time:
            flash('End time must be after start time.', 'danger')
            return redirect(url_for('examiner_slots'))

        if max_capacity < 1:
            flash('Maximum capacity must be at least 1.', 'danger')
            return redirect(url_for('examiner_slots'))

        slot = ExaminationSlot(
            examination_id=exam.id,
            examiner_id=profile.id,
            date=slot_date,
            start_time=start_time,
            end_time=end_time,
            max_capacity=max_capacity,
            available_seats=max_capacity,
            status='Available'
        )

        db.session.add(slot)
        db.session.commit()
        flash('Examination slot created successfully.', 'success')

        return redirect(url_for('examiner_slots'))


    open_exams = Examination.query.filter(
        Examination.status == 'Slot Creation',
        Examination.slot_creation_start <= today,
        Examination.slot_creation_end >= today
    ).all()

    my_slots = ExaminationSlot.query.filter_by(examiner_id=profile.id).all()
    
    return render_template('examiner_slots.html', slots=my_slots, open_exams=open_exams, today=today)

# update slots : before booking starts
@app.route('/examiner/slots/<int:slot_id>/edit', methods=['GET', 'POST'])
@role_required('Examiner')
def examiner_edit_slot(slot_id):
    profile = get_approved_examiner()
    if not profile:
        session.clear()
        return redirect(url_for('login'))

    slot = db.get_or_404(ExaminationSlot, slot_id)

    if slot.examiner_id != profile.id:
        flash('Access denied: You can only edit your own examination slots.', 'danger')
        return redirect(url_for('examiner_slots'))

    # Block editing once student booking starts or if any booking already exists
    exam = slot.examination
    if exam.status in ['Booking Open', 'Closed', 'Completed'] or date.today() >= exam.slot_booking_start or slot.bookings:
        flash('Cannot edit this slot because student booking has already started.', 'warning')
        return redirect(url_for('examiner_slots'))

    if request.method == 'POST':
        slot_date = datetime.strptime(request.form.get('date'), '%Y-%m-%d').date()
        start_time = datetime.strptime(request.form.get('start_time'), '%H:%M').time()
        end_time = datetime.strptime(request.form.get('end_time'), '%H:%M').time()
        max_capacity = int(request.form.get('max_capacity'))

        if start_time >= end_time:
            flash('End time must be after start time.', 'danger')
            return redirect(url_for('examiner_edit_slot', slot_id=slot.id))

        slot.date = slot_date
        slot.start_time = start_time
        slot.end_time = end_time
        slot.max_capacity = max_capacity
        slot.available_seats = max_capacity

        db.session.commit()

        flash('Examination slot updated.', 'success')
        return redirect(url_for('examiner_slots'))

    return render_template('examiner_edit_slot.html', slot=slot)

# remove slots : before booking starts
@app.route('/examiner/slots/<int:slot_id>/delete', methods=['POST'])
@role_required('Examiner')
def examiner_delete_slot(slot_id):
    profile = get_approved_examiner()
    if not profile:
        session.clear()
        return redirect(url_for('login'))

    slot = db.get_or_404(ExaminationSlot, slot_id)

    if slot.examiner_id != profile.id:
        flash('Access denied: You can only delete your own examination slots.', 'danger')
        return redirect(url_for('examiner_slots'))


    exam = slot.examination
    if exam.status in ['Booking Open', 'Closed', 'Completed'] or date.today() >= exam.slot_booking_start or slot.bookings:
        flash('Cannot remove this slot after student booking has started.', 'warning')
        return redirect(url_for('examiner_slots'))

    db.session.delete(slot)
    db.session.commit()
    flash('Examination slot removed.', 'info')
    return redirect(url_for('examiner_slots'))

#View booked students for a slot
@app.route('/examiner/slots/<int:slot_id>/students')
@role_required('Examiner')
def examiner_slot_students(slot_id):
    profile = get_approved_examiner()
    if not profile:
        session.clear()
        return redirect(url_for('login'))

    slot = db.get_or_404(ExaminationSlot, slot_id)

    # OWNERSHIP GATE
    if slot.examiner_id != profile.id:
        flash('Access denied: You can only view students booked into your own slots.', 'danger')
        return redirect(url_for('examiner_slots'))

    return render_template('examiner_slot_students.html', slot=slot)

# Evaluation student using rubrics
@app.route('/examiner/bookings/<int:booking_id>/evaluate', methods=['GET', 'POST'])
@role_required('Examiner')
def examiner_evaluate_booking(booking_id):
    profile = get_approved_examiner()
    if not profile:
        session.clear()
        return redirect(url_for('login'))

    booking = db.get_or_404(Booking, booking_id)

    if booking.slot.examiner_id != profile.id:
        flash('Access denied: You can only evaluate students booked into your own slots.', 'danger')
        return redirect(url_for('examiner_slots'))

    if booking.status == 'Cancelled':
        flash('Cannot evaluate a cancelled booking.', 'warning')
        return redirect(url_for('examiner_slot_students', slot_id=booking.slot_id))

    exam = booking.slot.examination
    rubrics = exam.rubrics

    if request.method == 'POST':

        if rubrics:
            for r in rubrics:
                marks = float(request.form.get(f'marks_{r.id}', 0))
                remarks = request.form.get(f'remarks_{r.id}', '').strip()

                if marks < 0 or marks > r.max_marks:
                    flash(f'Marks for "{r.criterion_name}" must be between 0 and {r.max_marks}.', 'danger')
                    return redirect(url_for('examiner_evaluate_booking', booking_id=booking.id))

                existing = Evaluation.query.filter_by(booking_id=booking.id, rubric_id=r.id).first()
                if existing:
                    existing.marks_obtained = marks
                    existing.remarks = remarks
                else:
                    db.session.add(Evaluation(
                        booking_id=booking.id,
                        rubric_id=r.id,
                        marks_obtained=marks,
                        remarks=remarks
                    ))
        else:
            marks = float(request.form.get('overall_marks', 0))
            remarks = request.form.get('overall_remarks', '').strip()
            if marks < 0 or marks > exam.max_marks:
                flash(f'Marks must be between 0 and {exam.max_marks}.', 'danger')
                return redirect(url_for('examiner_evaluate_booking', booking_id=booking.id))

            existing = Evaluation.query.filter_by(booking_id=booking.id, rubric_id=None).first()
            if existing:
                existing.marks_obtained = marks
                existing.remarks = remarks
            else:
                db.session.add(Evaluation(
                    booking_id=booking.id,
                    rubric_id=None,
                    marks_obtained=marks,
                    remarks=remarks
                ))

        # Mark booking as Completed so it no longer shows up under "Pending Evaluations"
        booking.status = 'Completed'
        db.session.commit()
        flash(f'Evaluation submitted for {booking.student.name}.', 'success')
        return redirect(url_for('examiner_slot_students', slot_id=booking.slot_id))

    # Build a dictionary {rubric_id: Evaluation} so the HTML form can pre-fill existing marks when editing
    existing_evals = {ev.rubric_id: ev for ev in booking.evaluations}
    return render_template(
        'examiner_evaluate.html',
        booking=booking,
        exam=exam,
        rubrics=rubrics,
        existing_evals=existing_evals
    )

# endregion


#  region STUDENT 

#---------- Student Dashboard Management -------------------

@app.route('/student/dashboard')
@role_required('Student')
def student_dashboard():
    student_id = session.get('user_id')
    today = date.today()

    available_exams = Examination.query.filter(
        Examination.status == 'Booking Open',
        Examination.slot_booking_start <= today,
        Examination.slot_booking_end >= today
    ).all()

    open_exam_ids = [e.id for e in available_exams]
    if open_exam_ids:
        available_slots_count = ExaminationSlot.query.filter(
            ExaminationSlot.examination_id.in_(open_exam_ids),
            ExaminationSlot.status == 'Available',
            ExaminationSlot.available_seats > 0
        ).count()
    else:
        available_slots_count = 0


    upcoming_bookings = (
        Booking.query
        .join(ExaminationSlot, Booking.slot_id == ExaminationSlot.id)
        .filter(
            Booking.student_id == student_id,
            Booking.status == 'Booked',
            ExaminationSlot.date >= today
        )
        .order_by(ExaminationSlot.date.asc(), ExaminationSlot.start_time.asc())
        .all()
    )

    completed_bookings = Booking.query.filter_by(student_id=student_id, status='Completed').all()

    stats = {
        'available_exams': len(available_exams),
        'available_slots': available_slots_count,
        'upcoming_exams': len(upcoming_bookings),
        'published_results': len(completed_bookings)
    }
    return render_template(
        'student_dashboard.html', 
        stats=stats,
        upcoming_bookings=upcoming_bookings,
        completed_bookings=completed_bookings
    )



#---------- Update student Profile -------------------
@app.route('/student/profile', methods = ['POST','GET'])
@role_required('Student')

def student_profile():
    student = db.get_or_404(User, session.get('user_id'))
    
    if request.method == 'POST':
        new_name = request.form.get('name').strip()
        new_email = request.form.get('email').strip()

        duplicate = User.query.filter_by(email=new_email).first()

        if duplicate and duplicate.id != student.id:
            flash('That eamil is already registered to another account.', 'danger')
            return redirect(url_for('student_profile'))

        student.name = new_name
        student.email = new_email
        session['user_name'] = new_name # sync navbar name

        db.session.commit()
        flash(
            'Profile updated successfully.',
            'success'
        )

        return redirect(url_for('student_profile'))

    return render_template('student_profile.html', student = student)


#---------- View search filter examination -------------------

@app.route('/student/exams')
@role_required('Student')
def student_exams():
    q = request.args.get('q', '').strip()
    exam_type = request.args.get('exam_type', '').strip()
    status_filter = request.args.get('status', '').strip()

    query = Examination.query.join(Course, Examination.course_id == Course.id).filter(
        Examination.status != 'Draft'
    )

    if q:
        query = query.filter(or_(
            Examination.exam_name.ilike(f'%{q}%'),
            Course.course_name.ilike(f'%{q}%'),
            Course.course_code.ilike(f'%{q}%')
        ))

    if exam_type:
        query = query.filter(Examination.exam_type == exam_type)

    if status_filter:
        query = query.filter(Examination.status == status_filter)

    exams = query.all()

    return render_template(
        'student_exams.html',
        exams = exams,
        q = q,
        exam_type = exam_type,
        status_filter = status_filter,
        today = date.today()
    )

#---------- View Available slots for an exam -------------------

@app.route('/student/exams/<int:exam_id>/slots')
@role_required('Student')
def student_exam_slots(exam_id):
    exam = db.get_or_404(Examination, exam_id)

    if exam.status == 'Draft':
        flash('This examination is not available.', 'warning')
        return redirect(url_for('student_exams'))

    student_id = session.get('user_id')
    today = date.today()

    existing_booking = (
        Booking.query
        .join(ExaminationSlot, Booking.slot_id == ExaminationSlot.id)
        .filter(
            Booking.student_id == student_id,
            ExaminationSlot.examination_id == exam.id,
            Booking.status.in_(['Booked', 'Completed'])
        )
        .first()
    )

    booking_is_open = (
        exam.status == 'Booking Open'
        and exam.slot_booking_start <= today <= exam.slot_booking_end
    )

    slots = (
        ExaminationSlot.query
        .filter_by(examination_id = exam.id)
        .order_by(ExaminationSlot.date.asc(), ExaminationSlot.start_time.asc())
        .all()
    )

    return render_template(
        'student_exam_slots.html',
        exam = exam,
        slots = slots,
        existing_booking = existing_booking,
        booking_is_open = booking_is_open
    )

#---------- Book an examination slots -------------------

@app.route('/student/slots/<int:slot_id>/book', methods=['POST'])
@role_required('Student')
def student_book_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)
    exam = slot.examination
    student_id = session.get('user_id')
    today = date.today()

    if exam.status != 'Booking Open' or not (exam.slot_booking_start <= today <= exam.slot_booking_end):
        flash('Slot booking is currently closed for this examination.', 'danger')
        return redirect(url_for('student_exam_slots', exam_id = exam.id))

    if slot.status != 'Available' or slot.available_seats <= 0:
        flash('This slot is already full or unavailable.', 'danger')
        return redirect(url_for('student_exam_slots', exam_id = exam.id))

    duplicate = (
        Booking.query
        .join(ExaminationSlot, Booking.slot_id == ExaminationSlot.id)
        .filter(
            Booking.student_id == student_id,
            ExaminationSlot.examination_id == exam.id,
            Booking.status.in_(['Booked', 'Completed'])
        )
        .first()
    )

    if duplicate:
        flash('You already have an active booking for this examination.', 'warning')
        return redirect(url_for('student_exam_slots', exam_id = exam.id))

    booking = Booking(
        student_id = student_id,
        slot_id = slot.id,
        booking_date = today,
        status = 'Booked'
    )

    slot.available_seats -= 1

    if slot.available_seats == 0:
        slot.status = 'Full'

    db.session.add(booking)
    db.session.commit()

    flash(f'Slot booked successfull for {exam.exam_name}!', 'success')
    return redirect(url_for('student_bookings'))

#---------- Schedule, booking status & history -------------------

@app.route('/student/bookings')
@role_required('Student')
def student_bookings():
    student_id = session.get('user_id')
    today = date.today()

    all_bookings = (
        Booking.query
        .join(ExaminationSlot, Booking.slot_id == ExaminationSlot.id)
        .filter(Booking.student_id == student_id)
        .order_by(ExaminationSlot.date.desc(), ExaminationSlot.start_time.desc())
        .all()
    )

    active_bookings = [b for b in all_bookings if b.status == 'Booked']
    history_bookings = [b for b in all_bookings if b.status in ['Completed', 'Cancelled']]

    return render_template(
        'student_bookings.html',
        active_bookings = active_bookings,
        history_bookings = history_bookings,
        today = today
    )

#---------- cancel booking before deadline -------------------

@app.route('/student/bookings/<int:booking_id>/cancel', methods=["POST"])
@role_required('Student')
def student_cancel_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != session.get('user_id'):
        flash('Access denied: You can only cancel your own bookings.', 'danger')
        return redirect(url_for('student_bookings'))

    if booking.status != 'Booked':
        flash('Only active bookings can be cancelled.', 'warning')
        return redirect(url_for('student_bookings'))

    exam = booking.slot.examination
    today = date.today()

    if exam.status != 'Booking Open' or today > exam.slot_booking_end:
        flash('Cannot cancel: The booking deadline for this examination has passed.', 'danger')
        return redirect(url_for('student_bookings'))

    booking.status = 'Cancelled'
    booking.slot.available_seats += 1
    if booking.slot.status == 'Full':
        booking.slot.status = 'Available'

    db.session.commit()
    flash('Booking cancelled and seat released.', 'info')
    return redirect(url_for('student_bookings'))

#---------- view published results and feedback -------------------

@app.route('/student/results/<int:booking_id>')
@role_required('Student')
def student_result(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != session.get('user_id'):
        flash('Access denied: You can only view your own results.', 'danger')
        return redirect(url_for('student_bookings'))

    if booking.status != 'Completed':
        flash('Results for this examination have not been published yet.', 'info')
        return redirect(url_for('student_bookings'))

    total_marks = sum(ev.marks_obtained for ev in booking.evaluations)
    
    return render_template('student_result.html', booking=booking, total_marks=total_marks)


# endregion

if __name__ == '__main__':
    app.run(
        debug=True,
        port=5000
    )


        
