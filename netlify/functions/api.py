import json
from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import face_recognition
import cv2
import numpy as np
from pymongo import MongoClient
from datetime import datetime

app = Flask(__name__)
CORS(app)

# MongoDB connection
client = MongoClient(os.environ.get('MONGODB_URI', 'mongodb+srv://your-mongodb-atlas-connection-string'))
db = client['attendance_system']

# Load known faces
known_face_encodings = []
known_face_names = []

def load_known_faces():
    global known_face_encodings, known_face_names
    known_face_encodings = []
    known_face_names = []
    for filename in os.listdir('images'):
        if filename.endswith('.jpg') or filename.endswith('.png'):
            image = face_recognition.load_image_file(f'images/{filename}')
            encoding = face_recognition.face_encodings(image)[0]
            known_face_encodings.append(encoding)
            known_face_names.append(filename.split('.')[0])

load_known_faces()

@app.route('/api/mark_attendance', methods=['POST'])
def mark_attendance():
    try:
        data = request.get_json()
        image_data = data['image']
        # Process image and mark attendance
        # This is a simplified version - in production, you'd decode base64 image
        return jsonify({'message': 'Attendance marked successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/students', methods=['GET', 'POST'])
def students():
    if request.method == 'GET':
        students = list(db.students.find({}, {'_id': 0}))
        return jsonify(students)
    elif request.method == 'POST':
        data = request.get_json()
        db.students.insert_one(data)
        return jsonify({'message': 'Student added successfully'})

@app.route('/api/classes', methods=['GET', 'POST'])
def classes():
    if request.method == 'GET':
        classes = list(db.classes.find({}, {'_id': 0}))
        return jsonify(classes)
    elif request.method == 'POST':
        data = request.get_json()
        db.classes.insert_one(data)
        return jsonify({'message': 'Class added successfully'})

@app.route('/api/attendance', methods=['GET'])
def attendance():
    attendance_records = list(db.attendance.find({}, {'_id': 0}))
    return jsonify(attendance_records)

def handler(event, context):
    return app(event, context)
