from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import math
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI(
    title="1D Adaptive Testing API",
    description="An adaptive testing system that dynamically selects questions based on student performance using IRT",
    version="1.0.0"
)

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# ============== PYDANTIC MODELS ==============

class Question(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    question_text: str
    options: List[str]
    correct_answer: str
    difficulty: float = Field(ge=0.1, le=1.0, description="Difficulty score from 0.1 (easy) to 1.0 (hard)")
    topic: str
    tags: List[str]
    explanation: Optional[str] = None

class QuestionResponse(BaseModel):
    id: str
    question_text: str
    options: List[str]
    difficulty: float
    topic: str
    question_number: int
    total_questions: int

class UserSession(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    student_name: str
    ability_score: float = 0.5  # Starting ability (theta in IRT)
    current_difficulty: float = 0.5
    questions_answered: int = 0
    correct_answers: int = 0
    incorrect_answers: int = 0
    response_history: List[Dict[str, Any]] = []
    topics_performance: Dict[str, Dict[str, int]] = {}  # {topic: {correct: x, incorrect: y}}
    status: str = "active"  # active, completed
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    max_questions: int = 10

class StartSessionRequest(BaseModel):
    student_name: str
    max_questions: int = 10

class SubmitAnswerRequest(BaseModel):
    session_id: str
    question_id: str
    selected_answer: str

class SubmitAnswerResponse(BaseModel):
    is_correct: bool
    correct_answer: str
    explanation: Optional[str]
    new_ability_score: float
    questions_remaining: int
    session_status: str

class SessionSummary(BaseModel):
    session_id: str
    student_name: str
    total_questions: int
    correct_answers: int
    incorrect_answers: int
    accuracy: float
    final_ability_score: float
    topics_performance: Dict[str, Dict[str, int]]
    difficulty_progression: List[float]
    status: str

class LearningPlanRequest(BaseModel):
    session_id: str

class LearningPlan(BaseModel):
    session_id: str
    student_name: str
    overall_performance: str
    weak_topics: List[str]
    study_plan: List[Dict[str, str]]
    encouragement: str

# ============== IRT FUNCTIONS ==============

def calculate_probability(ability: float, difficulty: float, discrimination: float = 1.0) -> float:
    """
    Calculate probability of correct answer using 2PL IRT model.
    P(correct) = 1 / (1 + exp(-a * (theta - b)))
    where:
    - theta = ability
    - b = difficulty
    - a = discrimination (default 1.0 for 1PL model)
    """
    exponent = -discrimination * (ability - difficulty)
    return 1 / (1 + math.exp(exponent))

def update_ability_score(current_ability: float, difficulty: float, is_correct: bool, 
                         learning_rate: float = 0.3) -> float:
    """
    Update ability score using IRT-based approach.
    Uses maximum likelihood estimation approximation.
    
    If correct: ability increases based on question difficulty
    If incorrect: ability decreases based on question difficulty
    """
    expected_prob = calculate_probability(current_ability, difficulty)
    
    # Actual outcome: 1 if correct, 0 if incorrect
    actual = 1 if is_correct else 0
    
    # Update based on difference between expected and actual
    # Harder questions give bigger boosts when correct
    # Easier questions give bigger penalties when incorrect
    adjustment = learning_rate * (actual - expected_prob)
    
    new_ability = current_ability + adjustment
    
    # Clamp to valid range [0.1, 1.0]
    return max(0.1, min(1.0, new_ability))

def select_next_difficulty(ability: float, is_correct: bool, 
                           step_up: float = 0.15, step_down: float = 0.12) -> float:
    """
    Select next question difficulty based on current ability and last answer.
    """
    if is_correct:
        new_difficulty = ability + step_up
    else:
        new_difficulty = ability - step_down
    
    # Clamp to valid range
    return max(0.1, min(1.0, new_difficulty))

# ============== DATABASE SEEDING ==============

async def seed_questions():
    """Seed the database with GRE-style questions if empty."""
    count = await db.questions.count_documents({})
    if count > 0:
        return
    
    questions = [
        # QUANTITATIVE - Algebra (Easy to Hard)
        {
            "id": str(uuid.uuid4()),
            "question_text": "Solve for x: 2x + 6 = 14",
            "options": ["2", "4", "6", "8"],
            "correct_answer": "4",
            "difficulty": 0.15,
            "topic": "Algebra",
            "tags": ["linear-equations", "basic"],
            "explanation": "2x + 6 = 14 → 2x = 8 → x = 4"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "If 3(x - 2) = 15, what is the value of x?",
            "options": ["5", "7", "9", "11"],
            "correct_answer": "7",
            "difficulty": 0.25,
            "topic": "Algebra",
            "tags": ["linear-equations", "distributive"],
            "explanation": "3(x - 2) = 15 → 3x - 6 = 15 → 3x = 21 → x = 7"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "Solve: x² - 9 = 0",
            "options": ["±3", "±9", "3 only", "9 only"],
            "correct_answer": "±3",
            "difficulty": 0.35,
            "topic": "Algebra",
            "tags": ["quadratic", "factoring"],
            "explanation": "x² = 9 → x = ±3"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "If 2x² + 5x - 3 = 0, what are the solutions?",
            "options": ["x = 0.5, x = -3", "x = -0.5, x = 3", "x = 1, x = -3", "x = -1, x = 3"],
            "correct_answer": "x = 0.5, x = -3",
            "difficulty": 0.55,
            "topic": "Algebra",
            "tags": ["quadratic", "factoring"],
            "explanation": "Using quadratic formula or factoring: (2x - 1)(x + 3) = 0"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "For what value of k does the equation x² + kx + 9 = 0 have exactly one solution?",
            "options": ["3", "6", "9", "±6"],
            "correct_answer": "±6",
            "difficulty": 0.75,
            "topic": "Algebra",
            "tags": ["quadratic", "discriminant"],
            "explanation": "For one solution, discriminant = 0: k² - 36 = 0, so k = ±6"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "If f(x) = x³ - 3x² + 2x, find f(2) - f(1)",
            "options": ["0", "1", "-1", "2"],
            "correct_answer": "0",
            "difficulty": 0.85,
            "topic": "Algebra",
            "tags": ["functions", "polynomials"],
            "explanation": "f(2) = 8 - 12 + 4 = 0, f(1) = 1 - 3 + 2 = 0, so f(2) - f(1) = 0"
        },
        
        # QUANTITATIVE - Arithmetic
        {
            "id": str(uuid.uuid4()),
            "question_text": "What is 25% of 80?",
            "options": ["15", "20", "25", "30"],
            "correct_answer": "20",
            "difficulty": 0.12,
            "topic": "Arithmetic",
            "tags": ["percentages", "basic"],
            "explanation": "25% of 80 = 0.25 × 80 = 20"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "If a shirt costs $60 after a 20% discount, what was the original price?",
            "options": ["$72", "$75", "$80", "$84"],
            "correct_answer": "$75",
            "difficulty": 0.40,
            "topic": "Arithmetic",
            "tags": ["percentages", "word-problems"],
            "explanation": "60 = 0.80 × original → original = 60/0.80 = $75"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "The ratio of boys to girls in a class is 3:5. If there are 24 students, how many are girls?",
            "options": ["9", "12", "15", "18"],
            "correct_answer": "15",
            "difficulty": 0.45,
            "topic": "Arithmetic",
            "tags": ["ratios", "word-problems"],
            "explanation": "Total parts = 8, each part = 24/8 = 3, girls = 5 × 3 = 15"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "A train travels 240 miles in 4 hours. If it increases speed by 25%, how long will the same journey take?",
            "options": ["2.8 hours", "3 hours", "3.2 hours", "3.5 hours"],
            "correct_answer": "3.2 hours",
            "difficulty": 0.60,
            "topic": "Arithmetic",
            "tags": ["speed", "percentages"],
            "explanation": "Original speed = 60 mph, new speed = 75 mph, time = 240/75 = 3.2 hours"
        },
        
        # QUANTITATIVE - Geometry
        {
            "id": str(uuid.uuid4()),
            "question_text": "What is the area of a rectangle with length 8 and width 5?",
            "options": ["13", "26", "40", "80"],
            "correct_answer": "40",
            "difficulty": 0.10,
            "topic": "Geometry",
            "tags": ["area", "rectangle", "basic"],
            "explanation": "Area = length × width = 8 × 5 = 40"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "A circle has a radius of 7. What is its area? (Use π ≈ 22/7)",
            "options": ["44", "154", "308", "616"],
            "correct_answer": "154",
            "difficulty": 0.30,
            "topic": "Geometry",
            "tags": ["area", "circle"],
            "explanation": "Area = πr² = (22/7) × 49 = 154"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "In a right triangle, if one leg is 6 and the hypotenuse is 10, what is the other leg?",
            "options": ["4", "6", "8", "12"],
            "correct_answer": "8",
            "difficulty": 0.50,
            "topic": "Geometry",
            "tags": ["pythagorean", "triangles"],
            "explanation": "a² + b² = c² → 36 + b² = 100 → b² = 64 → b = 8"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "A cylinder has radius 3 and height 7. What is its volume? (Use π ≈ 22/7)",
            "options": ["63", "66", "189", "198"],
            "correct_answer": "198",
            "difficulty": 0.65,
            "topic": "Geometry",
            "tags": ["volume", "cylinder"],
            "explanation": "Volume = πr²h = (22/7) × 9 × 7 = 198"
        },
        
        # VERBAL - Vocabulary (Easy to Hard)
        {
            "id": str(uuid.uuid4()),
            "question_text": "Choose the word most similar in meaning to 'HAPPY':",
            "options": ["Sad", "Joyful", "Angry", "Tired"],
            "correct_answer": "Joyful",
            "difficulty": 0.12,
            "topic": "Vocabulary",
            "tags": ["synonyms", "basic"],
            "explanation": "Happy and joyful both express positive emotions of pleasure."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "EPHEMERAL most nearly means:",
            "options": ["Permanent", "Short-lived", "Beautiful", "Mysterious"],
            "correct_answer": "Short-lived",
            "difficulty": 0.55,
            "topic": "Vocabulary",
            "tags": ["synonyms", "advanced"],
            "explanation": "Ephemeral means lasting for a very short time."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "UBIQUITOUS most nearly means:",
            "options": ["Rare", "Present everywhere", "Ancient", "Dangerous"],
            "correct_answer": "Present everywhere",
            "difficulty": 0.65,
            "topic": "Vocabulary",
            "tags": ["synonyms", "advanced"],
            "explanation": "Ubiquitous means present, appearing, or found everywhere."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "RECALCITRANT most nearly means:",
            "options": ["Cooperative", "Stubbornly resistant", "Intelligent", "Generous"],
            "correct_answer": "Stubbornly resistant",
            "difficulty": 0.80,
            "topic": "Vocabulary",
            "tags": ["synonyms", "gre-level"],
            "explanation": "Recalcitrant means having an obstinately uncooperative attitude."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "OBSEQUIOUS most nearly means:",
            "options": ["Hostile", "Excessively compliant", "Indifferent", "Ambitious"],
            "correct_answer": "Excessively compliant",
            "difficulty": 0.90,
            "topic": "Vocabulary",
            "tags": ["synonyms", "gre-level"],
            "explanation": "Obsequious means obedient or attentive to an excessive degree."
        },
        
        # VERBAL - Reading Comprehension
        {
            "id": str(uuid.uuid4()),
            "question_text": "In the sentence 'The dog ran quickly,' what part of speech is 'quickly'?",
            "options": ["Noun", "Verb", "Adjective", "Adverb"],
            "correct_answer": "Adverb",
            "difficulty": 0.20,
            "topic": "Reading Comprehension",
            "tags": ["grammar", "parts-of-speech"],
            "explanation": "Quickly modifies the verb 'ran' and is therefore an adverb."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "Which sentence is grammatically correct?",
            "options": ["Me and him went to the store.", "Him and I went to the store.", "He and I went to the store.", "I and he went to the store."],
            "correct_answer": "He and I went to the store.",
            "difficulty": 0.35,
            "topic": "Reading Comprehension",
            "tags": ["grammar", "pronouns"],
            "explanation": "Subject pronouns (He, I) are used as the subject of a sentence."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "The author's tone in a passage describing a war memorial as 'a solemn reminder of sacrifice' is most likely:",
            "options": ["Humorous", "Reverent", "Sarcastic", "Indifferent"],
            "correct_answer": "Reverent",
            "difficulty": 0.50,
            "topic": "Reading Comprehension",
            "tags": ["tone", "inference"],
            "explanation": "Words like 'solemn' and 'sacrifice' indicate a respectful, reverent tone."
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "In argumentation, an 'ad hominem' fallacy involves:",
            "options": ["Attacking the argument's logic", "Attacking the person making the argument", "Using emotional appeals", "Citing false authorities"],
            "correct_answer": "Attacking the person making the argument",
            "difficulty": 0.70,
            "topic": "Reading Comprehension",
            "tags": ["logic", "fallacies"],
            "explanation": "Ad hominem attacks the character of the arguer rather than the argument itself."
        },
        
        # Additional harder questions
        {
            "id": str(uuid.uuid4()),
            "question_text": "If log₂(x) + log₂(x-2) = 3, find x.",
            "options": ["2", "4", "6", "8"],
            "correct_answer": "4",
            "difficulty": 0.85,
            "topic": "Algebra",
            "tags": ["logarithms", "advanced"],
            "explanation": "log₂(x(x-2)) = 3 → x² - 2x = 8 → x² - 2x - 8 = 0 → (x-4)(x+2) = 0, x = 4 (positive)"
        },
        {
            "id": str(uuid.uuid4()),
            "question_text": "The probability of event A is 0.4 and event B is 0.3. If A and B are independent, what is P(A and B)?",
            "options": ["0.12", "0.70", "0.10", "0.58"],
            "correct_answer": "0.12",
            "difficulty": 0.55,
            "topic": "Arithmetic",
            "tags": ["probability", "independence"],
            "explanation": "For independent events: P(A and B) = P(A) × P(B) = 0.4 × 0.3 = 0.12"
        },
    ]
    
    await db.questions.insert_many(questions)
    # Create index for efficient querying
    await db.questions.create_index([("difficulty", 1)])
    await db.questions.create_index([("topic", 1)])
    logger.info(f"Seeded {len(questions)} questions into database")

# ============== API ENDPOINTS ==============

@api_router.get("/", tags=["Health"])
async def root():
    """Health check endpoint."""
    return {"message": "1D Adaptive Testing API is running", "version": "1.0.0"}

@api_router.post("/start-session", response_model=UserSession, tags=["Session"])
async def start_session(request: StartSessionRequest):
    """
    Start a new adaptive testing session.
    Initializes student at baseline difficulty of 0.5.
    """
    session = UserSession(
        student_name=request.student_name,
        max_questions=request.max_questions,
        ability_score=0.5,
        current_difficulty=0.5
    )
    
    doc = session.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['completed_at'] = None
    
    await db.sessions.insert_one(doc)
    logger.info(f"Started session {session.id} for student {request.student_name}")
    
    return session

@api_router.get("/next-question", response_model=QuestionResponse, tags=["Questions"])
async def get_next_question(session_id: str):
    """
    Get the next question based on current ability score.
    Selects question closest to current difficulty level.
    """
    # Get session
    session = await db.sessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session['status'] == 'completed':
        raise HTTPException(status_code=400, detail="Session already completed")
    
    if session['questions_answered'] >= session['max_questions']:
        raise HTTPException(status_code=400, detail="Maximum questions reached. Session complete.")
    
    # Get IDs of already answered questions
    answered_ids = [r['question_id'] for r in session['response_history']]
    
    # Find question closest to current difficulty that hasn't been answered
    target_difficulty = session['current_difficulty']
    
    # Query for unanswered questions, sorted by closeness to target difficulty
    pipeline = [
        {"$match": {"id": {"$nin": answered_ids}}},
        {"$addFields": {
            "diff_distance": {"$abs": {"$subtract": ["$difficulty", target_difficulty]}}
        }},
        {"$sort": {"diff_distance": 1}},
        {"$limit": 1}
    ]
    
    questions = await db.questions.aggregate(pipeline).to_list(1)
    
    if not questions:
        # No more questions available
        await db.sessions.update_one(
            {"id": session_id},
            {"$set": {"status": "completed", "completed_at": datetime.now(timezone.utc).isoformat()}}
        )
        raise HTTPException(status_code=400, detail="No more questions available. Session complete.")
    
    question = questions[0]
    
    return QuestionResponse(
        id=question['id'],
        question_text=question['question_text'],
        options=question['options'],
        difficulty=question['difficulty'],
        topic=question['topic'],
        question_number=session['questions_answered'] + 1,
        total_questions=session['max_questions']
    )

@api_router.post("/submit-answer", response_model=SubmitAnswerResponse, tags=["Questions"])
async def submit_answer(request: SubmitAnswerRequest):
    """
    Submit an answer and get updated ability score.
    Uses IRT to update ability and select next difficulty.
    """
    # Get session
    session = await db.sessions.find_one({"id": request.session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session['status'] == 'completed':
        raise HTTPException(status_code=400, detail="Session already completed")
    
    # Get question
    question = await db.questions.find_one({"id": request.question_id}, {"_id": 0})
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    
    # Check answer
    is_correct = request.selected_answer == question['correct_answer']
    
    # Update ability score using IRT
    new_ability = update_ability_score(
        session['ability_score'],
        question['difficulty'],
        is_correct
    )
    
    # Calculate next difficulty
    next_difficulty = select_next_difficulty(new_ability, is_correct)
    
    # Update topic performance
    topics_performance = session.get('topics_performance', {})
    topic = question['topic']
    if topic not in topics_performance:
        topics_performance[topic] = {"correct": 0, "incorrect": 0}
    
    if is_correct:
        topics_performance[topic]["correct"] += 1
    else:
        topics_performance[topic]["incorrect"] += 1
    
    # Create response history entry
    response_entry = {
        "question_id": request.question_id,
        "topic": topic,
        "difficulty": question['difficulty'],
        "selected_answer": request.selected_answer,
        "correct_answer": question['correct_answer'],
        "is_correct": is_correct,
        "ability_before": session['ability_score'],
        "ability_after": new_ability,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    # Update counters
    questions_answered = session['questions_answered'] + 1
    correct_answers = session['correct_answers'] + (1 if is_correct else 0)
    incorrect_answers = session['incorrect_answers'] + (0 if is_correct else 1)
    
    # Check if session should be completed
    session_status = "active"
    completed_at = None
    if questions_answered >= session['max_questions']:
        session_status = "completed"
        completed_at = datetime.now(timezone.utc).isoformat()
    
    # Update session in database
    await db.sessions.update_one(
        {"id": request.session_id},
        {"$set": {
            "ability_score": new_ability,
            "current_difficulty": next_difficulty,
            "questions_answered": questions_answered,
            "correct_answers": correct_answers,
            "incorrect_answers": incorrect_answers,
            "topics_performance": topics_performance,
            "status": session_status,
            "completed_at": completed_at
        },
        "$push": {"response_history": response_entry}}
    )
    
    logger.info(f"Session {request.session_id}: Q{questions_answered} {'correct' if is_correct else 'incorrect'}, ability: {session['ability_score']:.3f} -> {new_ability:.3f}")
    
    return SubmitAnswerResponse(
        is_correct=is_correct,
        correct_answer=question['correct_answer'],
        explanation=question.get('explanation'),
        new_ability_score=round(new_ability, 3),
        questions_remaining=session['max_questions'] - questions_answered,
        session_status=session_status
    )

@api_router.get("/session/{session_id}", response_model=SessionSummary, tags=["Session"])
async def get_session_summary(session_id: str):
    """
    Get detailed summary of a testing session.
    """
    session = await db.sessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Extract difficulty progression
    difficulty_progression = [r['difficulty'] for r in session.get('response_history', [])]
    
    accuracy = 0.0
    if session['questions_answered'] > 0:
        accuracy = round(session['correct_answers'] / session['questions_answered'] * 100, 1)
    
    return SessionSummary(
        session_id=session['id'],
        student_name=session['student_name'],
        total_questions=session['questions_answered'],
        correct_answers=session['correct_answers'],
        incorrect_answers=session['incorrect_answers'],
        accuracy=accuracy,
        final_ability_score=round(session['ability_score'], 3),
        topics_performance=session.get('topics_performance', {}),
        difficulty_progression=difficulty_progression,
        status=session['status']
    )

@api_router.get("/questions/stats", tags=["Admin"])
async def get_question_stats():
    """Get statistics about questions in the database."""
    pipeline = [
        {"$group": {
            "_id": "$topic",
            "count": {"$sum": 1},
            "avg_difficulty": {"$avg": "$difficulty"},
            "min_difficulty": {"$min": "$difficulty"},
            "max_difficulty": {"$max": "$difficulty"}
        }},
        {"$sort": {"_id": 1}}
    ]
    
    stats = await db.questions.aggregate(pipeline).to_list(100)
    total = await db.questions.count_documents({})
    
    return {
        "total_questions": total,
        "by_topic": stats
    }

@api_router.post("/generate-learning-plan", response_model=LearningPlan, tags=["AI Insights"])
async def generate_learning_plan(request: LearningPlanRequest):
    """
    Generate a personalized 3-step learning plan using LLM.
    Analyzes student's performance and creates targeted study recommendations.
    """
    # Get session
    session = await db.sessions.find_one({"id": request.session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session['questions_answered'] < 1:
        raise HTTPException(status_code=400, detail="Complete at least one question before generating a learning plan")
    
    # Analyze performance
    topics_performance = session.get('topics_performance', {})
    
    # Identify weak topics (accuracy < 60% or more incorrect than correct)
    weak_topics = []
    for topic, perf in topics_performance.items():
        total = perf['correct'] + perf['incorrect']
        if total > 0:
            accuracy = perf['correct'] / total
            if accuracy < 0.6:
                weak_topics.append({
                    "topic": topic,
                    "accuracy": round(accuracy * 100, 1),
                    "correct": perf['correct'],
                    "incorrect": perf['incorrect']
                })
    
    # Sort by accuracy (weakest first)
    weak_topics.sort(key=lambda x: x['accuracy'])
    
    # Get missed questions details
    missed_questions = [
        r for r in session.get('response_history', []) 
        if not r['is_correct']
    ]
    
    # Determine overall performance level
    accuracy = session['correct_answers'] / session['questions_answered'] if session['questions_answered'] > 0 else 0
    if accuracy >= 0.8:
        performance_level = "Excellent"
    elif accuracy >= 0.6:
        performance_level = "Good"
    elif accuracy >= 0.4:
        performance_level = "Developing"
    else:
        performance_level = "Needs Improvement"
    
    # Check if LLM API key is configured
    api_key = os.environ.get('OPENAI_API_KEY') or os.environ.get('ANTHROPIC_API_KEY')
    
    if api_key:
        # Use LLM for personalized plan
        try:
            from openai import AsyncOpenAI
            import json
            
            client = AsyncOpenAI(api_key=api_key)
            
            # Build topics performance string
            topics_str = "\n".join([
                f"- {topic}: {perf['correct']}/{perf['correct']+perf['incorrect']} correct ({round(perf['correct']/(perf['correct']+perf['incorrect'])*100, 1)}%)" 
                for topic, perf in topics_performance.items() 
                if perf['correct']+perf['incorrect'] > 0
            ])
            
            # Build weak areas string
            weak_str = "\n".join([f"- {w['topic']}: {w['accuracy']}% accuracy" for w in weak_topics]) if weak_topics else "No major weak areas identified"
            
            prompt = f"""Based on the following student performance data, create a personalized 3-step study plan.

Student: {session['student_name']}
Questions Answered: {session['questions_answered']}
Correct Answers: {session['correct_answers']}
Accuracy: {round(accuracy * 100, 1)}%
Final Ability Score: {round(session['ability_score'], 3)} (scale 0.1-1.0)

Topics Performance:
{topics_str}

Weak Areas (accuracy < 60%):
{weak_str}

Create a JSON response with exactly this structure:
{{
    "study_plan": [
        {{"step": "1", "title": "Step title", "description": "Detailed actionable advice"}},
        {{"step": "2", "title": "Step title", "description": "Detailed actionable advice"}},
        {{"step": "3", "title": "Step title", "description": "Detailed actionable advice"}}
    ],
    "encouragement": "A brief motivational message"
}}

Focus on:
1. Addressing the weakest topics first
2. Providing specific, actionable study strategies
3. Recommending resources or practice types
4. Building from fundamentals to advanced concepts"""

            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are an expert GRE tutor. Always respond with valid JSON only, no markdown formatting."},
                    {"role": "user", "content": prompt}
                ],
                response_format={ "type": "json_object" }
            )
            
            response_text = response.choices[0].message.content
            
            # Clean response (remove markdown code blocks if present)
            response_text = response.strip()
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
            response_text = response_text.strip()
            
            try:
                llm_response = json.loads(response_text)
                study_plan = llm_response.get('study_plan', [])
                encouragement = llm_response.get('encouragement', "Keep up the great work!")
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                logger.warning(f"JSON parse failed, response: {response_text[:200]}")
                study_plan = generate_default_study_plan(weak_topics, performance_level)
                encouragement = "Keep practicing and you'll improve!"
                
        except Exception as e:
            logger.error(f"LLM error: {e}")
            study_plan = generate_default_study_plan(weak_topics, performance_level)
            encouragement = "Keep practicing and you'll improve!"
    else:
        # Generate rule-based plan without LLM
        study_plan = generate_default_study_plan(weak_topics, performance_level)
        encouragement = "Keep practicing and you'll see improvement!"
    
    return LearningPlan(
        session_id=session['id'],
        student_name=session['student_name'],
        overall_performance=performance_level,
        weak_topics=[w['topic'] for w in weak_topics],
        study_plan=study_plan,
        encouragement=encouragement
    )

def generate_default_study_plan(weak_topics: List[Dict], performance_level: str) -> List[Dict[str, str]]:
    """Generate a rule-based study plan without LLM."""
    plan = []
    
    if weak_topics:
        weakest = weak_topics[0]['topic']
        plan.append({
            "step": "1",
            "title": f"Focus on {weakest}",
            "description": f"Your weakest area is {weakest} with {weak_topics[0]['accuracy']}% accuracy. Review fundamental concepts and practice basic problems before moving to harder ones."
        })
        
        if len(weak_topics) > 1:
            second_weak = weak_topics[1]['topic']
            plan.append({
                "step": "2",
                "title": f"Strengthen {second_weak}",
                "description": f"After improving {weakest}, focus on {second_weak}. Practice mixed problem sets that combine these topics."
            })
        else:
            plan.append({
                "step": "2",
                "title": "Practice Under Time Pressure",
                "description": "Take timed practice tests to build speed and accuracy. Start with 2 minutes per question and gradually reduce."
            })
    else:
        plan.append({
            "step": "1",
            "title": "Maintain Your Strengths",
            "description": "You're performing well across topics! Continue regular practice to maintain your skills."
        })
        plan.append({
            "step": "2",
            "title": "Challenge Yourself",
            "description": "Try harder difficulty questions to push your abilities further. Focus on questions rated 0.7+ difficulty."
        })
    
    plan.append({
        "step": "3",
        "title": "Review and Consolidate",
        "description": "Create a summary of key formulas and concepts. Review wrong answers to understand mistakes and prevent them in future."
    })
    
    return plan

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    """Seed questions on startup."""
    await seed_questions()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
