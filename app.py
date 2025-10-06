from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import random

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz_app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    score = db.Column(db.Integer, default=0)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# Quiz Questions Model
class QuizQuestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(500), nullable=False)
    option1 = db.Column(db.String(200), nullable=False)
    option2 = db.Column(db.String(200), nullable=False)
    option3 = db.Column(db.String(200), nullable=False)
    option4 = db.Column(db.String(200), nullable=False)
    correct_option = db.Column(db.Integer, nullable=False)  # 1,2,3,4
    category = db.Column(db.String(100), default="General")

# Create tables and sample questions
with app.app_context():
    db.create_all()
    
    # Add sample questions if none exist
    if QuizQuestion.query.count() == 0:
        sample_questions = [
            QuizQuestion(
                question="Which Ferrari model was the first to feature a turbocharged V8 engine?",
                option1="Ferrari 288 GTO",
                option2="Ferrari F40",
                option3="Ferrari 308 GTB",
                option4="Ferrari Testarossa",
                correct_option=1,
                category="Ferrari History"
            ),
            QuizQuestion(
                question="What year was Ferrari founded?",
                option1="1939",
                option2="1947",
                option3="1950",
                option4="1960",
                correct_option=2,
                category="Ferrari History"
            ),
            QuizQuestion(
                question="Which Ferrari holds the Fiorano lap record for production cars?",
                option1="Ferrari SF90 Stradale",
                option2="Ferrari LaFerrari",
                option3="Ferrari 812 Superfast",
                option4="Ferrari F8 Tributo",
                correct_option=1,
                category="Ferrari Performance"
            ),
            QuizQuestion(
                question="What does the 'F1' in Ferrari F1 stand for?",
                option1="Formula 1",
                option2="Ferrari 1",
                option3="Fast 1",
                option4="First 1",
                correct_option=1,
                category="Ferrari Racing"
            ),
            QuizQuestion(
                question="Which color is traditionally associated with Ferrari racing cars?",
                option1="Blue",
                option2="Red",
                option3="Yellow",
                option4="Green",
                correct_option=2,
                category="Ferrari Tradition"
            )
        ]
        db.session.add_all(sample_questions)
        db.session.commit()

# Routes
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('quiz'))
    return render_template('login.html')

@app.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return jsonify({'success': False, 'message': 'Email and password are required'})
        
        if len(password) < 6:
            return jsonify({'success': False, 'message': 'Password must be at least 6 characters'})
        
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return jsonify({'success': False, 'message': 'User already exists with this email'})
        
        new_user = User(email=email)
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        session['user_id'] = new_user.id
        session['user_email'] = new_user.email
        session['current_question'] = 0
        session['score'] = 0
        session['answers'] = []
        
        return jsonify({
            'success': True, 
            'message': 'Registration successful!',
            'redirect': url_for('quiz')
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return jsonify({'success': False, 'message': 'Email and password are required'})
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['user_email'] = user.email
            session['current_question'] = 0
            session['score'] = 0
            session['answers'] = []
            
            return jsonify({
                'success': True, 
                'message': 'Login successful!',
                'redirect': url_for('quiz')
            })
        else:
            return jsonify({'success': False, 'message': 'Invalid email or password'})
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/quiz')
def quiz():
    if 'user_id' not in session:
        return redirect(url_for('home'))
    
    questions = QuizQuestion.query.all()
    if not questions:
        return "No questions available"
    
    current_q_index = session.get('current_question', 0)
    if current_q_index >= len(questions):
        return redirect(url_for('results'))
    
    question = questions[current_q_index]
    return render_template('quiz.html', 
                         question=question,
                         current_q=current_q_index + 1,
                         total_q=len(questions))

@app.route('/submit_answer', methods=['POST'])
def submit_answer():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    try:
        data = request.get_json()
        selected_option = data.get('selected_option')
        
        questions = QuizQuestion.query.all()
        current_q_index = session.get('current_question', 0)
        
        if current_q_index >= len(questions):
            return jsonify({'success': False, 'message': 'Quiz completed'})
        
        question = questions[current_q_index]
        
        # Check if answer is correct
        is_correct = (selected_option == question.correct_option)
        if is_correct:
            session['score'] = session.get('score', 0) + 1
        
        # Store answer
        answers = session.get('answers', [])
        answers.append({
            'question_id': question.id,
            'selected_option': selected_option,
            'is_correct': is_correct
        })
        session['answers'] = answers
        
        # Move to next question
        session['current_question'] = current_q_index + 1
        
        # Check if quiz is complete
        if current_q_index + 1 >= len(questions):
            # Update user score in database
            user = User.query.get(session['user_id'])
            user.score = session['score']
            db.session.commit()
            
            return jsonify({
                'success': True,
                'completed': True,
                'redirect': url_for('results')
            })

        
        return jsonify({
            'success': True,
            'completed': False,
            'is_correct': is_correct,
            'correct_answer': question.correct_option
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/results')
def results():
    if 'user_id' not in session:
        return redirect(url_for('home'))
    
    total_questions = QuizQuestion.query.count()
    score = session.get('score', 0)
    answers = session.get('answers', [])
    
    return render_template('results.html',
                         score=score,
                         total_questions=total_questions,
                         answers=answers)

@app.route('/restart_quiz')
def restart_quiz():
    if 'user_id' not in session:
        return redirect(url_for('home'))
    
    session['current_question'] = 0
    session['score'] = 0
    session['answers'] = []
    return redirect(url_for('quiz'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)