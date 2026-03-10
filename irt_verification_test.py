#!/usr/bin/env python3
"""
Detailed IRT Adaptive Algorithm Verification Test
"""

import requests
import json
import time
from datetime import datetime

def test_irt_adaptive_logic():
    """Test specific IRT algorithm behaviors"""
    base_url = "http://localhost:8000"
    
    print("🧮 Testing IRT Adaptive Algorithm Logic")
    print("="*50)
    
    # Start new session
    session_response = requests.post(f"{base_url}/api/start-session", json={
        "student_name": f"IRTTest_{datetime.now().strftime('%H%M%S')}",
        "max_questions": 6
    })
    
    if session_response.status_code != 200:
        print("❌ Failed to start session")
        return False
        
    session_id = session_response.json()['id']
    print(f"✅ Started test session: {session_id}")
    
    # Track progression
    progression = []
    
    for i in range(6):
        # Get next question
        q_response = requests.get(f"{base_url}/api/next-question", params={"session_id": session_id})
        if q_response.status_code != 200:
            print(f"❌ Failed to get question {i+1}")
            break
            
        question = q_response.json()
        print(f"\n📝 Question {question['question_number']}: {question['topic']}")
        print(f"   Difficulty: {question['difficulty']}")
        
        # Get session state before answering
        session_response = requests.get(f"{base_url}/api/session/{session_id}")
        session_before = session_response.json()
        ability_before = session_before['final_ability_score']
        
        # Submit strategic answers to test adaptation
        if i < 3:
            # Try to answer first 3 correctly by using first option
            selected_answer = question['options'][0]
            strategy = "Attempt Correct"
        else:
            # Try to answer last 3 incorrectly by using last option
            selected_answer = question['options'][-1]
            strategy = "Attempt Incorrect"
            
        submit_response = requests.post(f"{base_url}/api/submit-answer", json={
            "session_id": session_id,
            "question_id": question['id'],
            "selected_answer": selected_answer
        })
        
        if submit_response.status_code != 200:
            print(f"❌ Failed to submit answer {i+1}")
            break
            
        result = submit_response.json()
        ability_after = result['new_ability_score']
        is_correct = result['is_correct']
        
        # Record progression
        progression.append({
            'question_num': i+1,
            'difficulty': question['difficulty'],
            'strategy': strategy,
            'is_correct': is_correct,
            'ability_before': ability_before,
            'ability_after': ability_after,
            'ability_change': ability_after - ability_before
        })
        
        print(f"   Strategy: {strategy}")
        print(f"   Result: {'✓' if is_correct else '✗'} {result['correct_answer']}")
        print(f"   Ability: {ability_before:.3f} → {ability_after:.3f} (Δ{ability_after - ability_before:+.3f})")
        
        time.sleep(0.3)
    
    # Analyze results
    print(f"\n📊 IRT Algorithm Analysis")
    print("-" * 40)
    
    correct_count = sum(1 for p in progression if p['is_correct'])
    print(f"Correct answers: {correct_count}/{len(progression)}")
    
    # Verify adaptive difficulty selection
    difficulties = [p['difficulty'] for p in progression]
    print(f"Difficulty progression: {[round(d, 3) for d in difficulties]}")
    
    # Check if difficulty adjusts based on performance
    difficulty_changes = []
    for i in range(1, len(difficulties)):
        change = difficulties[i] - difficulties[i-1]
        prev_correct = progression[i-1]['is_correct']
        difficulty_changes.append({
            'after_correct': prev_correct,
            'difficulty_change': change,
            'appropriate': (prev_correct and change >= 0) or (not prev_correct and change <= 0)
        })
    
    appropriate_changes = sum(1 for dc in difficulty_changes if dc['appropriate'])
    print(f"Appropriate difficulty adjustments: {appropriate_changes}/{len(difficulty_changes)}")
    
    # Check ability score changes
    ability_changes = []
    for p in progression:
        if p['is_correct'] and p['ability_change'] > 0:
            ability_changes.append("✓ Increased after correct")
        elif not p['is_correct'] and p['ability_change'] < 0:
            ability_changes.append("✓ Decreased after incorrect")
        elif p['ability_change'] == 0:
            ability_changes.append("⚠ No change (at boundary)")
        else:
            ability_changes.append("❌ Unexpected change")
    
    print("\nAbility Score Changes:")
    for change in ability_changes:
        print(f"  {change}")
    
    # Test learning plan generation
    print(f"\n🎯 Testing Learning Plan Generation")
    plan_response = requests.post(f"{base_url}/api/generate-learning-plan", json={"session_id": session_id})
    
    if plan_response.status_code == 200:
        plan = plan_response.json()
        print(f"✅ Learning plan generated")
        print(f"   Performance level: {plan['overall_performance']}")
        print(f"   Weak topics: {plan['weak_topics']}")
        print(f"   Study plan steps: {len(plan['study_plan'])}")
        
        # Verify study plan structure
        for step in plan['study_plan']:
            if 'step' in step and 'title' in step and 'description' in step:
                print(f"   ✓ Step {step['step']}: {step['title']}")
            else:
                print(f"   ❌ Malformed step: {step}")
    else:
        print(f"❌ Learning plan failed: {plan_response.status_code}")
    
    print(f"\n✅ IRT Algorithm Test Complete")
    return True

if __name__ == "__main__":
    test_irt_adaptive_logic()