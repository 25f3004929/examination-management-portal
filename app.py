from functools import wraps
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
from models import db, User, ExaminerProfile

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

@app.route('/admin/dashboard')
@role_required('Admin')
def admin_dashboard():
    return render_template('admin_dashboard.html')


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


        
