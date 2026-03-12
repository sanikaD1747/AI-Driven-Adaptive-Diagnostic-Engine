import React, { useState } from "react";
import "./App.css"; // Ensure styles load
import axios from "axios";
import { Loader2, BrainCircuit, ArrowRight, CheckCircle2, XCircle, ChevronRight, Target, Activity } from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "http://localhost:8000";
const API = `${BACKEND_URL}/api`;

const Home = () => {
  const [screen, setScreen] = useState("start"); // start, test, summary, plan
  const [studentName, setStudentName] = useState("");
  const [session, setSession] = useState(null);
  const [currentQuestion, setCurrentQuestion] = useState(null);
  const [loading, setLoading] = useState(false);

  // Feedback state for current answer
  const [answerFeedback, setAnswerFeedback] = useState(null); // { isCorrect, correctAnswer, explanation }

  // Summary and Plan states
  const [summary, setSummary] = useState(null);
  const [learningPlan, setLearningPlan] = useState(null);

  const startSession = async () => {
    if (!studentName.trim()) return;
    setLoading(true);
    try {
      const { data } = await axios.post(`${API}/start-session`, {
        student_name: studentName,
        max_questions: 5 // Demo constraint
      });
      setSession(data);
      await fetchNextQuestion(data.id);
    } catch (err) {
      console.error(err);
      alert("Failed to start session. Open console for details.");
    }
    setLoading(false);
  };

  const fetchNextQuestion = async (sessionId) => {
    setLoading(true);
    try {
      const { data } = await axios.get(`${API}/next-question?session_id=${sessionId}`);
      setCurrentQuestion(data);
      setScreen("test");
    } catch (err) {
      if (err.response?.status === 400 && err.response?.data?.detail?.includes("complete")) {
        await fetchSummary(sessionId);
      } else {
        console.error(err);
      }
    }
    setLoading(false);
  };

  const submitAnswer = async (answer) => {
    setLoading(true);
    try {
      const { data } = await axios.post(`${API}/submit-answer`, {
        session_id: session.id,
        question_id: currentQuestion.id,
        selected_answer: answer
      });

      setAnswerFeedback({
        isCorrect: data.is_correct,
        correctAnswer: data.correct_answer,
        explanation: data.explanation,
        sessionStatus: data.session_status
      });

    } catch (err) {
      console.error(err);
      alert("Error submitting answer.");
    }
    setLoading(false);
  };

  const processNextStep = async () => {
    const status = answerFeedback.sessionStatus;
    setAnswerFeedback(null);
    setCurrentQuestion(null);

    if (status === "completed") {
      await fetchSummary(session.id);
    } else {
      await fetchNextQuestion(session.id);
    }
  };

  const fetchSummary = async (sessionId) => {
    setLoading(true);
    try {
      const { data } = await axios.get(`${API}/session/${sessionId}`);
      setSummary(data);
      setScreen("summary");
    } catch (err) {
      console.error(err);
    }
    setLoading(false);
  };

  const fetchLearningPlan = async () => {
    setLoading(true);
    try {
      const { data } = await axios.post(`${API}/generate-learning-plan`, {
        session_id: session.id
      });
      setLearningPlan(data);
      setScreen("plan");
    } catch (err) {
      console.error(err);
      alert("Please configure OpenAI API keys on backend or check logs.");
    }
    setLoading(false);
  };

  const restart = () => {
    setSession(null);
    setCurrentQuestion(null);
    setSummary(null);
    setLearningPlan(null);
    setScreen("start");
  };

  // UI Components
  if (screen === "start") {
    return (
      <div className="min-h-screen bg-neutral-950 flex flex-col items-center justify-center p-6 bg-gradient-to-br from-neutral-950 via-neutral-900 to-indigo-950/20">
        <div className="max-w-md w-full backdrop-blur-3xl bg-white/5 border border-white/10 rounded-3xl p-8 shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 right-0 p-8 w-40 h-40 bg-indigo-500/20 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2 pointer-events-none" />

          <div className="flex items-center gap-3 mb-8">
            <div className="p-3 bg-indigo-500/20 rounded-xl">
              <BrainCircuit className="w-8 h-8 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-white/60">Adaptive Engine</h1>
              <p className="text-white/40 text-sm">Diagnostic Assessment</p>
            </div>
          </div>

          <h2 className="text-3xl font-light text-white mb-2">Welcome</h2>
          <p className="text-white/60 mb-8 block leading-relaxed">This diagnostic will dynamically adapt to your performance. Begin by entering your name.</p>

          <input
            type="text"
            placeholder="E.g. Jane Doe"
            value={studentName}
            onChange={(e) => setStudentName(e.target.value)}
            className="w-full bg-white/5 border border-white/10 rounded-2xl p-4 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500/50 mb-6 transition-all"
            onKeyDown={(e) => e.key === "Enter" && startSession()}
          />

          <button
            onClick={startSession}
            disabled={loading || !studentName.trim()}
            className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-2xl p-4 font-medium transition-all flex items-center justify-center gap-2 group"
          >
            {loading ? <Loader2 className="animate-spin w-5 h-5" /> : (
              <>Start Diagnostic <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" /></>
            )}
          </button>
        </div>
      </div>
    );
  }

  if (screen === "test" && currentQuestion) {
    return (
      <div className="min-h-screen bg-neutral-950 flex flex-col items-center justify-center p-6 bg-gradient-to-br from-neutral-950 via-neutral-900 to-emerald-950/20">
        <div className="max-w-2xl w-full">
          <div className="flex justify-between items-center mb-6 text-white/50 text-sm font-medium">
            <span className="flex items-center gap-2"><Target className="w-4 h-4" /> Question {currentQuestion.question_number} / {currentQuestion.total_questions}</span>
            <span className="flex items-center gap-2"><Activity className="w-4 h-4" /> Difficulty: {Math.round(currentQuestion.difficulty * 100)}%</span>
            <span className="uppercase tracking-widest">{currentQuestion.topic}</span>
          </div>

          <div className="backdrop-blur-3xl bg-white/5 border border-white/10 rounded-3xl p-8 mb-6 shadow-2xl">
            <h2 className="text-2xl font-normal text-white mb-8 leading-relaxed">
              {currentQuestion.question_text}
            </h2>

            <div className="space-y-3">
              {currentQuestion.options.map((opt, i) => {
                const isSelected = answerFeedback?.selected_answer === opt;
                const isCorrectMatch = answerFeedback?.correctAnswer === opt;

                let btnStyle = "bg-white/5 hover:bg-white/10 border-white/10 text-white/80";

                if (answerFeedback) {
                  if (isCorrectMatch) {
                    btnStyle = "bg-emerald-500/20 border-emerald-500/50 text-emerald-300 ring-1 ring-emerald-500/50";
                  } else if (isSelected && !answerFeedback.isCorrect) {
                    btnStyle = "bg-rose-500/20 border-rose-500/50 text-rose-300 ring-1 ring-rose-500/50";
                  } else {
                    btnStyle = "bg-white/5 border-white/10 text-white/40 opacity-50";
                  }
                }

                return (
                  <button
                    key={i}
                    disabled={loading || answerFeedback !== null}
                    onClick={() => {
                      setAnswerFeedback({ selected_answer: opt }); // Optimistic setup
                      submitAnswer(opt);
                    }}
                    className={`w-full p-4 rounded-2xl border text-left transition-all ${btnStyle} flex items-center gap-3 group`}
                  >
                    <div className="w-8 h-8 rounded-full bg-white/10 flex flex-shrink-0 items-center justify-center text-sm font-medium group-hover:bg-white/20 transition-colors">
                      {String.fromCharCode(65 + i)}
                    </div>
                    <span>{opt}</span>

                    {answerFeedback && isCorrectMatch && <CheckCircle2 className="w-5 h-5 ml-auto text-emerald-400" />}
                    {answerFeedback && isSelected && !answerFeedback.isCorrect && <XCircle className="w-5 h-5 ml-auto text-rose-400" />}
                  </button>
                )
              })}
            </div>
          </div>

          {answerFeedback && (
            <div className={`p-6 rounded-3xl backdrop-blur-md mb-6 border flex gap-4 ${answerFeedback.isCorrect ? 'bg-emerald-500/10 border-emerald-500/20' : 'bg-rose-500/10 border-rose-500/20'}`}>
              <div className="flex-1">
                <h3 className={`font-medium mb-1 ${answerFeedback.isCorrect ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {answerFeedback.isCorrect ? "Correct!" : "Incorrect"}
                </h3>
                <p className="text-white/70 text-sm leading-relaxed">{answerFeedback.explanation || `The correct answer is ${answerFeedback.correctAnswer}`}</p>
              </div>
              <div>
                <button
                  onClick={processNextStep}
                  className="px-6 py-3 bg-white/10 hover:bg-white/20 text-white rounded-xl font-medium transition-colors flex items-center gap-2"
                >
                  Continue <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    );
  }

  if (screen === "summary" && summary) {
    return (
      <div className="min-h-screen bg-neutral-950 flex flex-col items-center justify-center p-6 bg-gradient-to-br from-neutral-950 via-neutral-900 to-blue-950/20">
        <div className="max-w-2xl w-full backdrop-blur-3xl bg-white/5 border border-white/10 rounded-3xl p-10 shadow-2xl relative">
          <div className="absolute top-0 right-0 p-8 w-60 h-60 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />

          <h2 className="text-3xl font-light text-white mb-2">Diagnostic Complete</h2>
          <p className="text-white/60 mb-8 block">Great job, {summary.student_name}. Here is your performance overview.</p>

          <div className="grid grid-cols-2 gap-4 mb-8">
            <div className="p-6 bg-white/5 rounded-2xl border border-white/5">
              <div className="text-white/40 text-sm mb-1 uppercase tracking-wider font-medium">Accuracy</div>
              <div className="text-4xl font-light text-white">{summary.accuracy}%</div>
            </div>
            <div className="p-6 bg-white/5 rounded-2xl border border-white/5">
              <div className="text-white/40 text-sm mb-1 uppercase tracking-wider font-medium">Ability Score</div>
              <div className="text-4xl font-light text-blue-400">{summary.final_ability_score.toFixed(2)}</div>
            </div>
          </div>

          <button
            onClick={fetchLearningPlan}
            disabled={loading}
            className="w-full bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-2xl p-4 font-medium transition-all flex items-center justify-center gap-2 mb-4"
          >
            {loading ? <Loader2 className="animate-spin w-5 h-5" /> : "Generate AI Learning Plan"}
          </button>

          <button onClick={restart} className="w-full text-white/50 hover:text-white transition-colors p-2 text-sm font-medium">
            Take another test
          </button>
        </div>
      </div>
    );
  }

  if (screen === "plan" && learningPlan) {
    return (
      <div className="min-h-screen bg-neutral-950 flex flex-col items-center py-20 px-6 bg-gradient-to-br from-neutral-950 via-neutral-900 to-fuchsia-950/20">
        <div className="max-w-3xl w-full">
          <div className="flex items-center gap-3 mb-8">
            <button onClick={restart} className="mr-auto text-white/50 hover:text-white transition-colors text-sm flex items-center gap-1 font-medium bg-white/5 px-4 py-2 rounded-full">
              Home
            </button>
          </div>

          <div className="backdrop-blur-3xl bg-white/5 border border-white/10 rounded-3xl p-10 shadow-2xl mb-8">
            <h2 className="text-3xl font-light text-white mb-2">Your AI Learning Plan</h2>
            <p className="text-white/60 mb-8 block leading-relaxed">{learningPlan.encouragement}</p>

            <div className="mb-10">
              <h3 className="text-sm uppercase tracking-wider font-bold text-white/40 mb-4">Target Areas</h3>
              <div className="flex flex-wrap gap-2">
                {learningPlan.weak_topics.map(t => (
                  <span key={t} className="px-4 py-2 bg-fuchsia-500/10 text-fuchsia-300 rounded-full text-sm font-medium border border-fuchsia-500/20">
                    {t}
                  </span>
                ))}
                {learningPlan.weak_topics.length === 0 && <span className="text-white/50 text-sm">No specific weak areas detected.</span>}
              </div>
            </div>

            <div className="space-y-6">
              <h3 className="text-sm uppercase tracking-wider font-bold text-white/40 mb-4">Recommended Steps</h3>
              {learningPlan.study_plan.map((step, i) => (
                <div key={i} className="flex gap-6 group">
                  <div className="flex flex-col items-center">
                    <div className="w-10 h-10 rounded-full bg-white/10 text-white font-medium flex justify-center items-center group-hover:bg-fuchsia-500/20 group-hover:text-fuchsia-300 transition-colors border border-white/10 group-hover:border-fuchsia-500/30">
                      {step.step}
                    </div>
                    {i !== learningPlan.study_plan.length - 1 && <div className="w-px h-full bg-white/10 mt-2 mb-2 group-hover:bg-fuchsia-500/20 transition-colors"></div>}
                  </div>
                  <div className="pb-8 pt-1">
                    <h4 className="text-xl font-medium text-white mb-2">{step.title}</h4>
                    <p className="text-white/60 leading-relaxed text-sm">{step.description}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-neutral-950 flex justify-center items-center">
      <Loader2 className="w-8 h-8 text-white/20 animate-spin" />
    </div>
  );
};

export default function App() {
  return <Home />;
}
