# 1-Dimension Adaptive Testing Prototype

A professional-grade adaptive testing system that dynamically selects questions based on student performance using Item Response Theory (IRT).

## Overview

This system revolutionizes how students learn by making assessments smarter. It determines a student's proficiency level by:
- Starting at a baseline difficulty of 0.5
- Adjusting question difficulty based on correct/incorrect answers
- Using IRT to refine ability scores after each response
- Generating AI-powered personalized learning plans

## Tech Stack

- **Backend**: Python (FastAPI)
- **Database**: MongoDB
- **AI Integration**: OpenAI GPT-4o-mini

## How to Run

### Prerequisites
- Python 3.9+
- MongoDB (local or Atlas)
- OpenAI API key (for AI insights)

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd adaptive-testing

# Install dependencies
cd backend
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your MongoDB URL and OpenAI API key
```

### Environment Variables

```env
MONGO_URL="mongodb://localhost:27017"
DB_NAME="adaptive_testing"
OPENAI_API_KEY="your-openai-api-key"
```

### Running the Server

```bash
cd backend
uvicorn server:app --host 0.0.0.0 --port 8001 --reload
```

The API will be available at `http://localhost:8001`

## Adaptive Algorithm Logic

### 1. Initial State
- Student starts at **ability score = 0.5** (mid-range)
- First question targets **difficulty = 0.5**

### 2. The Adaptive Loop

```
If student answers CORRECTLY:
    → Next question difficulty INCREASES (+0.15)
    → Ability score increases based on IRT
    
If student answers INCORRECTLY:
    → Next question difficulty DECREASES (-0.12)
    → Ability score decreases based on IRT
```

### 3. IRT-Based Ability Updates

We use the **2-Parameter Logistic (2PL) IRT Model**:

```
P(correct) = 1 / (1 + exp(-a * (θ - b)))

Where:
- θ (theta) = student's ability score
- b = question difficulty
- a = discrimination parameter (default: 1.0)
```

**Ability Update Formula:**
```python
new_ability = current_ability + learning_rate * (actual - expected)

Where:
- actual = 1 if correct, 0 if incorrect
- expected = P(correct) from IRT model
- learning_rate = 0.3
```

This means:
- **Correct on hard question** → Large ability increase
- **Incorrect on easy question** → Large ability decrease
- **Expected outcomes** → Small adjustments

### 4. Question Selection

Questions are selected by finding the closest match to the target difficulty that hasn't been answered yet.

## API Documentation

### Base URL
```
http://localhost:8001/api
```

### Endpoints

#### Health Check
```
GET /api/
```
Returns API status and version.

---

#### Start Session
```
POST /api/start-session
```
**Request Body:**
```json
{
    "student_name": "John Doe",
    "max_questions": 10
}
```
**Response:** Session object with ID, initial ability (0.5), and status.

---

#### Get Next Question
```
GET /api/next-question?session_id={session_id}
```
**Response:**
```json
{
    "id": "question-uuid",
    "question_text": "Solve for x: 2x + 6 = 14",
    "options": ["2", "4", "6", "8"],
    "difficulty": 0.5,
    "topic": "Algebra",
    "question_number": 1,
    "total_questions": 10
}
```

---

#### Submit Answer
```
POST /api/submit-answer
```
**Request Body:**
```json
{
    "session_id": "session-uuid",
    "question_id": "question-uuid",
    "selected_answer": "4"
}
```
**Response:**
```json
{
    "is_correct": true,
    "correct_answer": "4",
    "explanation": "2x + 6 = 14 → 2x = 8 → x = 4",
    "new_ability_score": 0.65,
    "questions_remaining": 9,
    "session_status": "active"
}
```

---

#### Get Session Summary
```
GET /api/session/{session_id}
```
**Response:**
```json
{
    "session_id": "uuid",
    "student_name": "John Doe",
    "total_questions": 10,
    "correct_answers": 7,
    "incorrect_answers": 3,
    "accuracy": 70.0,
    "final_ability_score": 0.72,
    "topics_performance": {
        "Algebra": {"correct": 3, "incorrect": 1},
        "Vocabulary": {"correct": 2, "incorrect": 1}
    },
    "difficulty_progression": [0.5, 0.65, 0.8, 0.68, ...],
    "status": "completed"
}
```

---

#### Generate Learning Plan (AI-Powered)
```
POST /api/generate-learning-plan
```
**Request Body:**
```json
{
    "session_id": "session-uuid"
}
```
**Response:**
```json
{
    "session_id": "uuid",
    "student_name": "John Doe",
    "overall_performance": "Good",
    "weak_topics": ["Geometry", "Vocabulary"],
    "study_plan": [
        {
            "step": "1",
            "title": "Master Geometry Fundamentals",
            "description": "Focus on area and perimeter formulas..."
        },
        {
            "step": "2",
            "title": "Build Vocabulary",
            "description": "Create flashcards for GRE-level words..."
        },
        {
            "step": "3",
            "title": "Practice Mixed Problems",
            "description": "Take timed practice tests..."
        }
    ],
    "encouragement": "Great progress! Keep practicing!"
}
```

---

#### Question Statistics
```
GET /api/questions/stats
```
Returns distribution of questions by topic with difficulty ranges.

## Database Schema

### Questions Collection
```javascript
{
    id: String (UUID),
    question_text: String,
    options: [String],
    correct_answer: String,
    difficulty: Number (0.1 - 1.0),
    topic: String,
    tags: [String],
    explanation: String (optional)
}
```

### UserSessions Collection
```javascript
{
    id: String (UUID),
    student_name: String,
    ability_score: Number (0.1 - 1.0),
    current_difficulty: Number,
    questions_answered: Number,
    correct_answers: Number,
    incorrect_answers: Number,
    response_history: [{
        question_id: String,
        topic: String,
        difficulty: Number,
        selected_answer: String,
        correct_answer: String,
        is_correct: Boolean,
        ability_before: Number,
        ability_after: Number,
        timestamp: DateTime
    }],
    topics_performance: {
        "Topic": { correct: Number, incorrect: Number }
    },
    status: String ("active" | "completed"),
    created_at: DateTime,
    completed_at: DateTime
}
```

## AI Log

### How AI Tools Were Used

1. **Development Assistance**: Used AI coding assistants to:
   - Generate the IRT probability calculation functions
   - Create the GRE-style question bank with varied difficulty levels
   - Design the MongoDB schema for optimal query performance
   - Write comprehensive test cases

2. **LLM Integration** (Phase 3): OpenAI GPT-4o-mini is used to:
   - Analyze student performance data
   - Identify patterns in mistakes
   - Generate personalized 3-step study plans
   - Provide motivational feedback

### Challenges AI Couldn't Solve

- **Tuning IRT parameters**: The learning rate and step sizes required manual experimentation to achieve smooth ability progression
- **Question difficulty calibration**: Assigning accurate difficulty scores (0.1-1.0) to questions required human judgment of GRE standards
- **Edge cases in adaptive logic**: Handling scenarios when no questions match the target difficulty required custom fallback logic

## Question Bank

The system is seeded with **25 GRE-style questions** across 5 topics:

| Topic | Count | Difficulty Range |
|-------|-------|-----------------|
| Algebra | 7 | 0.15 - 0.85 |
| Arithmetic | 5 | 0.12 - 0.60 |
| Geometry | 4 | 0.10 - 0.65 |
| Vocabulary | 5 | 0.12 - 0.90 |
| Reading Comprehension | 4 | 0.20 - 0.70 |

## Testing

Run the backend tests:
```bash
python -m pytest backend_test.py -v
```

## License

MIT License
