#!/usr/bin/env python3
"""
Comprehensive Backend API Test Suite for Adaptive Testing System
Tests all endpoints, adaptive logic, and IRT ability score updates
"""

import requests
import sys
import time
import json
from datetime import datetime
from typing import Dict, List, Any

class AdaptiveTestingAPITester:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({'Content-Type': 'application/json'})
        self.tests_run = 0
        self.tests_passed = 0
        self.test_session_id = None
        self.questions_seen = []
        self.ability_progression = []
        
    def log(self, message: str):
        """Log a test message with timestamp"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
        
    def run_test(self, name: str, method: str, endpoint: str, expected_status: int, 
                 data: Dict = None, params: Dict = None) -> tuple[bool, Dict]:
        """Run a single API test and return success status with response data"""
        url = f"{self.base_url}/api/{endpoint}"
        self.tests_run += 1
        
        self.log(f"🔍 Testing {name}...")
        
        try:
            if method.upper() == 'GET':
                response = self.session.get(url, params=params)
            elif method.upper() == 'POST':
                response = self.session.post(url, json=data, params=params)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
                
            success = response.status_code == expected_status
            
            if success:
                self.tests_passed += 1
                self.log(f"✅ {name} - Status: {response.status_code}")
                try:
                    return True, response.json()
                except:
                    return True, {}
            else:
                self.log(f"❌ {name} - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    self.log(f"   Error details: {error_data}")
                    return False, error_data
                except:
                    self.log(f"   Response text: {response.text[:200]}")
                    return False, {}
                    
        except Exception as e:
            self.log(f"❌ {name} - Exception: {str(e)}")
            return False, {}
    
    def test_health_check(self) -> bool:
        """Test the health check endpoint"""
        success, response = self.run_test(
            "Health Check",
            "GET", 
            "", 
            200
        )
        
        if success:
            if "message" in response and "1D Adaptive Testing API is running" in response["message"]:
                self.log("   ✓ Health check message verified")
                return True
        
        self.log("   ⚠️ Health check response format unexpected")
        return success

    def test_start_session(self) -> bool:
        """Test starting a new session"""
        test_data = {
            "student_name": f"TestStudent_{datetime.now().strftime('%H%M%S')}",
            "max_questions": 8
        }
        
        success, response = self.run_test(
            "Start Session",
            "POST",
            "start-session",
            200,
            data=test_data
        )
        
        if success and 'id' in response:
            self.test_session_id = response['id']
            
            # Validate session data
            expected_fields = ['id', 'student_name', 'ability_score', 'current_difficulty', 'max_questions']
            missing_fields = [f for f in expected_fields if f not in response]
            
            if missing_fields:
                self.log(f"   ⚠️ Missing fields in session: {missing_fields}")
                return False
                
            if response['ability_score'] != 0.5:
                self.log(f"   ⚠️ Expected initial ability_score 0.5, got {response['ability_score']}")
                return False
                
            if response['current_difficulty'] != 0.5:
                self.log(f"   ⚠️ Expected initial difficulty 0.5, got {response['current_difficulty']}")
                return False
                
            self.log(f"   ✓ Session created with ID: {self.test_session_id}")
            self.log(f"   ✓ Initial ability score: {response['ability_score']}")
            self.log(f"   ✓ Initial difficulty: {response['current_difficulty']}")
            return True
            
        return False
    
    def test_get_next_question(self) -> tuple[bool, Dict]:
        """Test getting the next question"""
        if not self.test_session_id:
            self.log("❌ No session ID available for testing questions")
            return False, {}
            
        success, response = self.run_test(
            "Get Next Question",
            "GET",
            "next-question",
            200,
            params={"session_id": self.test_session_id}
        )
        
        if success:
            expected_fields = ['id', 'question_text', 'options', 'difficulty', 'topic', 'question_number', 'total_questions']
            missing_fields = [f for f in expected_fields if f not in response]
            
            if missing_fields:
                self.log(f"   ⚠️ Missing fields in question: {missing_fields}")
                return False, {}
                
            if len(response['options']) < 2:
                self.log(f"   ⚠️ Question should have multiple options, got {len(response['options'])}")
                return False, {}
                
            if not (0.1 <= response['difficulty'] <= 1.0):
                self.log(f"   ⚠️ Difficulty should be 0.1-1.0, got {response['difficulty']}")
                return False, {}
                
            self.questions_seen.append({
                'id': response['id'],
                'difficulty': response['difficulty'],
                'topic': response['topic'],
                'correct_answer': None  # We don't know this yet
            })
            
            self.log(f"   ✓ Question {response['question_number']}/{response['total_questions']}")
            self.log(f"   ✓ Topic: {response['topic']}, Difficulty: {response['difficulty']}")
            return True, response
            
        return False, {}
    
    def test_submit_answer(self, question_id: str, selected_answer: str, expected_correct: bool = None) -> tuple[bool, Dict]:
        """Test submitting an answer"""
        if not self.test_session_id:
            self.log("❌ No session ID available for submitting answer")
            return False, {}
            
        submit_data = {
            "session_id": self.test_session_id,
            "question_id": question_id,
            "selected_answer": selected_answer
        }
        
        success, response = self.run_test(
            f"Submit Answer ({'Correct' if expected_correct else 'Incorrect' if expected_correct is False else 'Unknown'})",
            "POST",
            "submit-answer",
            200,
            data=submit_data
        )
        
        if success:
            expected_fields = ['is_correct', 'correct_answer', 'new_ability_score', 'questions_remaining', 'session_status']
            missing_fields = [f for f in expected_fields if f not in response]
            
            if missing_fields:
                self.log(f"   ⚠️ Missing fields in submit response: {missing_fields}")
                return False, {}
                
            is_correct = response['is_correct']
            new_ability = response['new_ability_score']
            
            # Store ability progression for later analysis
            self.ability_progression.append({
                'question_id': question_id,
                'is_correct': is_correct,
                'ability_score': new_ability
            })
            
            # Update questions_seen with correct answer
            for q in self.questions_seen:
                if q['id'] == question_id:
                    q['correct_answer'] = response['correct_answer']
                    q['is_correct'] = is_correct
                    break
                    
            self.log(f"   ✓ Answer was {'correct' if is_correct else 'incorrect'}")
            self.log(f"   ✓ New ability score: {new_ability}")
            self.log(f"   ✓ Questions remaining: {response['questions_remaining']}")
            
            # Verify expected correctness if provided
            if expected_correct is not None and is_correct != expected_correct:
                self.log(f"   ⚠️ Expected answer to be {'correct' if expected_correct else 'incorrect'}")
                return False, response
                
            return True, response
            
        return False, {}
    
    def test_adaptive_logic_flow(self) -> bool:
        """Test the complete adaptive flow with multiple questions"""
        if not self.test_session_id:
            self.log("❌ No session ID available for adaptive flow testing")
            return False
            
        self.log("🧠 Testing Adaptive Logic Flow...")
        
        initial_ability = 0.5
        previous_ability = initial_ability
        
        for i in range(5):  # Test with 5 questions
            # Get next question
            success, question = self.test_get_next_question()
            if not success:
                self.log(f"   ❌ Failed to get question {i+1}")
                return False
                
            # For testing purposes, we'll alternate between correct and incorrect answers
            # and pick the first option for correct, second for incorrect
            if i % 2 == 0:  # Even questions: try to answer correctly
                selected_answer = question['options'][0]  # Assume first option is correct sometimes
                expected_correct = True
            else:  # Odd questions: answer incorrectly
                selected_answer = question['options'][-1]  # Pick last option as likely incorrect
                expected_correct = False
                
            # Submit answer (don't enforce expected correctness, just observe)
            success, result = self.test_submit_answer(question['id'], selected_answer, expected_correct=None)
            if not success:
                self.log(f"   ❌ Failed to submit answer for question {i+1}")
                return False
                
            current_ability = result['new_ability_score']
            is_correct = result['is_correct']
            
            # Analyze ability score change
            if is_correct and current_ability <= previous_ability:
                self.log(f"   ⚠️ Warning: Ability didn't increase after correct answer (was {previous_ability}, now {current_ability})")
            elif not is_correct and current_ability >= previous_ability:
                self.log(f"   ⚠️ Warning: Ability didn't decrease after incorrect answer (was {previous_ability}, now {current_ability})")
            else:
                self.log(f"   ✓ Ability score changed appropriately: {previous_ability} → {current_ability}")
                
            previous_ability = current_ability
            
            time.sleep(0.5)  # Small delay between questions
            
        self.log("✅ Adaptive logic flow completed")
        return True
    
    def test_session_summary(self) -> bool:
        """Test getting session summary"""
        if not self.test_session_id:
            self.log("❌ No session ID available for summary testing")
            return False
            
        success, response = self.run_test(
            "Get Session Summary",
            "GET",
            f"session/{self.test_session_id}",
            200
        )
        
        if success:
            expected_fields = ['session_id', 'student_name', 'total_questions', 'accuracy', 'final_ability_score', 'topics_performance', 'difficulty_progression']
            missing_fields = [f for f in expected_fields if f not in response]
            
            if missing_fields:
                self.log(f"   ⚠️ Missing fields in summary: {missing_fields}")
                return False
                
            self.log(f"   ✓ Total questions answered: {response['total_questions']}")
            self.log(f"   ✓ Accuracy: {response['accuracy']}%")
            self.log(f"   ✓ Final ability score: {response['final_ability_score']}")
            self.log(f"   ✓ Topics covered: {list(response['topics_performance'].keys())}")
            self.log(f"   ✓ Difficulty progression: {response['difficulty_progression']}")
            
            return True
            
        return False
    
    def test_learning_plan_generation(self) -> bool:
        """Test AI-powered learning plan generation"""
        if not self.test_session_id:
            self.log("❌ No session ID available for learning plan testing")
            return False
            
        plan_data = {
            "session_id": self.test_session_id
        }
        
        success, response = self.run_test(
            "Generate Learning Plan",
            "POST",
            "generate-learning-plan",
            200,
            data=plan_data
        )
        
        if success:
            expected_fields = ['session_id', 'student_name', 'overall_performance', 'weak_topics', 'study_plan', 'encouragement']
            missing_fields = [f for f in expected_fields if f not in response]
            
            if missing_fields:
                self.log(f"   ⚠️ Missing fields in learning plan: {missing_fields}")
                return False
                
            # Verify study plan structure
            study_plan = response['study_plan']
            if not isinstance(study_plan, list) or len(study_plan) != 3:
                self.log(f"   ⚠️ Study plan should be a list of 3 steps, got {len(study_plan) if isinstance(study_plan, list) else 'not a list'}")
                return False
                
            for i, step in enumerate(study_plan, 1):
                if not isinstance(step, dict) or 'step' not in step or 'title' not in step or 'description' not in step:
                    self.log(f"   ⚠️ Step {i} missing required fields")
                    return False
                    
            self.log(f"   ✓ Overall performance: {response['overall_performance']}")
            self.log(f"   ✓ Weak topics: {response['weak_topics']}")
            self.log(f"   ✓ Study plan has 3 steps")
            self.log(f"   ✓ Encouragement message provided")
            
            return True
            
        return False
    
    def test_question_stats(self) -> bool:
        """Test question statistics endpoint"""
        success, response = self.run_test(
            "Get Question Stats",
            "GET",
            "questions/stats",
            200
        )
        
        if success:
            if 'total_questions' not in response or 'by_topic' not in response:
                self.log("   ⚠️ Missing required fields in question stats")
                return False
                
            total_questions = response['total_questions']
            by_topic = response['by_topic']
            
            if total_questions < 20:  # We seeded 25 questions
                self.log(f"   ⚠️ Expected at least 20 questions, got {total_questions}")
                return False
                
            topics = [topic['_id'] for topic in by_topic]
            expected_topics = ['Algebra', 'Arithmetic', 'Geometry', 'Vocabulary', 'Reading Comprehension']
            
            missing_topics = [t for t in expected_topics if t not in topics]
            if missing_topics:
                self.log(f"   ⚠️ Missing expected topics: {missing_topics}")
                
            self.log(f"   ✓ Total questions: {total_questions}")
            self.log(f"   ✓ Topics available: {topics}")
            
            return True
            
        return False
    
    def test_error_scenarios(self) -> bool:
        """Test various error scenarios"""
        self.log("🔍 Testing Error Scenarios...")
        
        # Test with invalid session ID
        success, _ = self.run_test(
            "Invalid Session - Next Question",
            "GET",
            "next-question",
            404,
            params={"session_id": "invalid-session-id"}
        )
        
        if not success:
            self.log("   ❌ Should return 404 for invalid session")
            return False
        
        # Test submitting answer with invalid session
        success, _ = self.run_test(
            "Invalid Session - Submit Answer",
            "POST", 
            "submit-answer",
            404,
            data={
                "session_id": "invalid-session-id",
                "question_id": "invalid-question-id", 
                "selected_answer": "A"
            }
        )
        
        if not success:
            self.log("   ❌ Should return 404 for invalid session in submit")
            return False
            
        # Test learning plan with insufficient questions
        new_session_data = {
            "student_name": "EmptyTestStudent",
            "max_questions": 1
        }
        
        success, session_response = self.run_test(
            "Create Empty Session",
            "POST",
            "start-session", 
            200,
            data=new_session_data
        )
        
        if success:
            empty_session_id = session_response['id']
            
            # Try to generate learning plan without answering questions
            success, _ = self.run_test(
                "Learning Plan - No Questions",
                "POST",
                "generate-learning-plan",
                400,
                data={"session_id": empty_session_id}
            )
            
            if not success:
                self.log("   ❌ Should return 400 for learning plan with no answered questions")
                return False
                
        self.log("✅ Error scenarios completed")
        return True
    
    def analyze_adaptive_behavior(self) -> bool:
        """Analyze if the adaptive algorithm is working correctly"""
        if len(self.ability_progression) < 3:
            self.log("⚠️ Not enough data to analyze adaptive behavior")
            return True
            
        self.log("📊 Analyzing Adaptive Behavior...")
        
        # Check if ability scores are changing appropriately
        ability_changes = 0
        appropriate_changes = 0
        
        for i in range(1, len(self.ability_progression)):
            current = self.ability_progression[i]
            previous = self.ability_progression[i-1]
            
            if current['ability_score'] != previous['ability_score']:
                ability_changes += 1
                
                # If previous answer was correct, ability should generally increase
                # If incorrect, ability should generally decrease
                if previous['is_correct'] and current['ability_score'] > previous['ability_score']:
                    appropriate_changes += 1
                elif not previous['is_correct'] and current['ability_score'] < previous['ability_score']:
                    appropriate_changes += 1
                    
        if ability_changes > 0:
            adaptivity_ratio = appropriate_changes / ability_changes
            self.log(f"   ✓ Ability score changes: {ability_changes}")
            self.log(f"   ✓ Appropriate changes: {appropriate_changes}/{ability_changes} ({adaptivity_ratio:.1%})")
            
            if adaptivity_ratio >= 0.7:  # 70% of changes should be appropriate
                self.log("   ✅ Adaptive algorithm appears to be working correctly")
                return True
            else:
                self.log("   ⚠️ Adaptive algorithm may not be working optimally")
                return False
        else:
            self.log("   ⚠️ No ability score changes detected")
            return False
    
    def print_summary(self):
        """Print final test summary"""
        self.log("\n" + "="*60)
        self.log("🎯 ADAPTIVE TESTING API TEST SUMMARY")
        self.log("="*60)
        self.log(f"Tests Run: {self.tests_run}")
        self.log(f"Tests Passed: {self.tests_passed}")
        self.log(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%" if self.tests_run > 0 else "No tests run")
        
        if self.test_session_id:
            self.log(f"Test Session ID: {self.test_session_id}")
            self.log(f"Questions Tested: {len(self.questions_seen)}")
            self.log(f"Ability Progression Points: {len(self.ability_progression)}")
        
        self.log("="*60)

def main():
    """Run the complete test suite"""
    print("🚀 Starting Adaptive Testing API Test Suite")
    print(f"🕐 Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    tester = AdaptiveTestingAPITester()
    
    # Run all tests
    try:
        # Basic functionality tests
        tests = [
            ("Health Check", tester.test_health_check),
            ("Start Session", tester.test_start_session),
            ("Question Stats", tester.test_question_stats),
            ("Adaptive Flow", tester.test_adaptive_logic_flow),
            ("Session Summary", tester.test_session_summary),
            ("Learning Plan Generation", tester.test_learning_plan_generation),
            ("Error Scenarios", tester.test_error_scenarios),
            ("Adaptive Analysis", tester.analyze_adaptive_behavior)
        ]
        
        for test_name, test_func in tests:
            tester.log(f"\n🧪 Running {test_name}...")
            try:
                result = test_func()
                if not result:
                    tester.log(f"⚠️ {test_name} had issues but continuing...")
            except Exception as e:
                tester.log(f"❌ {test_name} failed with exception: {str(e)}")
    
    except KeyboardInterrupt:
        tester.log("\n⚠️ Testing interrupted by user")
    except Exception as e:
        tester.log(f"\n❌ Critical error during testing: {str(e)}")
    
    # Print final summary
    tester.print_summary()
    
    # Return appropriate exit code
    success_rate = tester.tests_passed / tester.tests_run if tester.tests_run > 0 else 0
    return 0 if success_rate >= 0.8 else 1

if __name__ == "__main__":
    sys.exit(main())