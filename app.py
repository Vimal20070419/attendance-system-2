import cv2
import face_recognition
import numpy
import os
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, FileField
from wtforms.validators import DataRequired
from pymongo import MongoClient
import secrets
from logger import setup_logger

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['UPLOAD_FOLDER'] = 'images'

# Set up logger
logger = setup_logger()

# MongoDB setup
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017/')
client = MongoClient(mongo_url)
db = client['sentinel_db']

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# User class for Flask-Login
class User(UserMixin):
    def __init__(self, username, password):
        self.id = username
        self.password = password

@login_manager.user_loader
def load_user(user_id):
    user_data = db.users.find_one({'username': user_id})
    if user_data:
        return User(user_data['username'], user_data['password'])
    return None

# WTForms
class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class StudentForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    student_id = StringField('Student ID', validators=[DataRequired()])
    class_name = StringField('Class', validators=[DataRequired()])
    submit = SubmitField('Add Student')

class ClassForm(FlaskForm):
    class_name = StringField('Class Name', validators=[DataRequired()])
    submit = SubmitField('Add Class')

# --- Face Recognition Setup ---

# Path to the folder containing images of known people
path = 'images' 
images = []
classNames = []
myList = os.listdir(path)

print("Loading known faces...")
for cl in myList:
    curImg = cv2.imread(f'{path}/{cl}')
    images.append(curImg)
    classNames.append(os.path.splitext(cl)[0])

print(f"Loaded {len(classNames)} known faces: {classNames}")

def findEncodings(images_list):
    """Encodes a list of images."""
    encodeList = []
    for img in images_list:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        try:
            encode = face_recognition.face_encodings(img)[0]
            encodeList.append(encode)
        except IndexError:
            print(f"Warning: No face found in image, skipping.")
    return encodeList

knownEncodings = findEncodings(images)
print('Encoding Complete.')

# --- Attendance Log Setup ---
attendance_log = {} # In-memory log, resets on server restart

def markAttendance(name):
    """Marks attendance for a student, ensuring only one entry per day."""
    today = datetime.now().strftime('%Y-%m-%d')
    now = datetime.now().strftime('%H:%M:%S')

    # Get student's class from database
    student = db.students.find_one({'name': name.lower()})
    class_name = student['class_name'] if student else 'Unknown'

    # Check if attendance already exists in MongoDB
    existing = db.attendance.find_one({'name': name, 'date': today})
    if not existing:
        db.attendance.insert_one({
            'name': name,
            'date': today,
            'time': now,
            'class': class_name
        })
        print(f"Attendance Marked: {name} (Class: {class_name}) at {now} on {today}")
        return True
    return False

# --- Flask Routes ---

@app.route('/')
@login_required
def index():
    """Serves the main HTML page."""
    return send_from_directory('.', 'frontend.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user_data = db.users.find_one({'username': form.username.data})
        if user_data and user_data['password'] == form.password.data:
            user = User(user_data['username'], user_data['password'])
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid username or password')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get attendance stats
    total_students = db.students.count_documents({})
    today = datetime.now().strftime('%Y-%m-%d')
    today_attendance = db.attendance.count_documents({'date': today})
    total_classes = db.classes.count_documents({})

    return render_template('dashboard.html',
                         total_students=total_students,
                         today_attendance=today_attendance,
                         total_classes=total_classes)

@app.route('/students', methods=['GET', 'POST'])
@login_required
def students():
    form = StudentForm()
    if form.validate_on_submit():
        db.students.insert_one({
            'name': form.name.data,
            'student_id': form.student_id.data,
            'class_name': form.class_name.data
        })
        flash('Student added successfully')
        return redirect(url_for('students'))

    students_list = list(db.students.find())
    return render_template('students.html', form=form, students=students_list)

@app.route('/classes', methods=['GET', 'POST'])
@login_required
def classes():
    form = ClassForm()
    if form.validate_on_submit():
        db.classes.insert_one({
            'class_name': form.class_name.data
        })
        flash('Class added successfully')
        return redirect(url_for('classes'))

    classes_list = list(db.classes.find())
    return render_template('classes.html', form=form, classes=classes_list)

@app.route('/attendance')
@login_required
def attendance():
    attendance_records = list(db.attendance.find().sort('date', -1))
    return render_template('attendance.html', attendance=attendance_records)

@app.route('/training')
@login_required
def training():
    return render_template('training.html')

@app.route('/upload', methods=['POST'])
@login_required
def upload():
    try:
        if 'image' not in request.files:
            return jsonify({'message': 'No image file provided'}), 400

        file = request.files['image']
        name = request.form.get('name')

        if file.filename == '' or not name:
            return jsonify({'message': 'Invalid file or name'}), 400

        # Save the image to the images folder
        filename = f"{name}.jpg"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # Reload encodings (simple restart would be needed for full reload)
        global knownEncodings, classNames
        images = []
        classNames = []
        myList = os.listdir(path)
        for cl in myList:
            curImg = cv2.imread(f'{path}/{cl}')
            images.append(curImg)
            classNames.append(os.path.splitext(cl)[0])
        knownEncodings = findEncodings(images)

        return jsonify({'message': 'Image uploaded and model updated successfully'})
    except Exception as e:
        print(f"Error uploading image: {str(e)}")
        return jsonify({'message': 'Error uploading image'}), 500

@app.route('/static/<path:filename>')
def static_files(filename):
    """Serves static files from js folder."""
    return send_from_directory('js', filename)

@app.route('/recognize', methods=['POST'])
def recognize_face():
    """Receives a video frame, recognizes faces, and marks attendance."""
    data = request.get_json()
    if 'image' not in data:
        return jsonify({'error': 'No image data found'}), 400

    # Decode the image
    img_data = numpy.frombuffer(bytes(data['image']), dtype=numpy.uint8)
    img = cv2.imdecode(img_data, cv2.IMREAD_COLOR)

    if img is None:
        return jsonify({'error': 'Failed to decode image'}), 400

    imgS = cv2.resize(img, (0, 0), None, 0.25, 0.25)
    imgS = cv2.cvtColor(imgS, cv2.COLOR_BGR2RGB)

    facesCurFrame = face_recognition.face_locations(imgS)
    encodesCurFrame = face_recognition.face_encodings(imgS, facesCurFrame)

    recognized_faces = []
    
    for encodeFace, faceLoc in zip(encodesCurFrame, facesCurFrame):
        matches = face_recognition.compare_faces(knownEncodings, encodeFace)
        faceDis = face_recognition.face_distance(knownEncodings, encodeFace)

        matchIndex = numpy.argmin(faceDis)

        if matches[matchIndex]:
            name = classNames[matchIndex].upper()
            
            # Scale face location back to original image size
            y1, x2, y2, x1 = faceLoc
            y1, x2, y2, x1 = y1 * 4, x2 * 4, y2 * 4, x1 * 4

            marked = markAttendance(name)
            
            recognized_faces.append({
                'name': name,
                'location': [y1, x2, y2, x1],
                'marked': marked  # True if newly marked, False if already marked
            })
        else:
            # Add logic for "Unknown" if needed
            pass

    return jsonify({'faces': recognized_faces})

@app.route('/welcome', methods=['GET'])
def welcome():
    """
    Returns a welcome message
    """
    logger.info(f"Request received: {request.method} {request.path}")
    return jsonify({'message': 'Welcome to the Flask API Service!'})

if __name__ == '__main__':
    # Create the images folder if it doesn't exist
    if not os.path.exists(path):
        os.makedirs(path)
        print(f"Created '{path}' directory. Add your .jpg images here.")
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
