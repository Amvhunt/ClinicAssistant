import { useState, useEffect, useRef, useCallback } from "react";

// In dev, Vite proxies /api → http://localhost:8000 (see vite.config.js)
// In production, serve the built frontend from FastAPI or set this to your API URL.
const API_BASE = "";

// ── Color palette & design tokens ──────────────────────────────────
const THEME = {
  bg: "#F0F4F3",
  surface: "#FFFFFF",
  primary: "#0D6E5B",
  primaryLight: "#E8F5F1",
  primaryDark: "#094D40",
  accent: "#FF6B35",
  accentLight: "#FFF0EA",
  text: "#1A2B2A",
  textMuted: "#5A706E",
  border: "#D4DDD9",
  userBubble: "#0D6E5B",
  userText: "#FFFFFF",
  botBubble: "#FFFFFF",
  botText: "#1A2B2A",
  shadow: "0 2px 12px rgba(13,110,91,0.08)",
  shadowHover: "0 4px 20px rgba(13,110,91,0.14)",
};

const LANGUAGES = {
  en: "English",
  yo: "Yoruba",
  ha: "Hausa",
  ig: "Igbo",
  pcm: "Pidgin",
  fr: "Français",
  pt: "Português",
};

// ── Main App ───────────────────────────────────────────────────────
export default function CarePlusChatbot() {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [options, setOptions] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState("greeting");
  const [language, setLanguage] = useState("en");
  const [bookingId, setBookingId] = useState(null);
  const [googleCalLink, setGoogleCalLink] = useState(null);
  const [showLangPicker, setShowLangPicker] = useState(false);
  const [animatingIdx, setAnimatingIdx] = useState(-1);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => { scrollToBottom(); }, [messages, scrollToBottom]);

  // ── Create session & send initial greeting ──
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch(`${API_BASE}/api/session`, { method: "POST" });
        const data = await res.json();
        setSessionId(data.session_id);
        await sendMessage("Hi", data.session_id);
      } catch (err) {
        setMessages([{
          role: "assistant",
          content: "⚠️ Cannot connect to the server. Please ensure the FastAPI backend is running on port 8000.",
        }]);
      }
    })();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const sendMessage = async (text, sid = sessionId) => {
    if (!text.trim() || !sid) return;

    const isInitial = text === "Hi" && messages.length === 0;
    if (!isInitial) {
      setMessages((prev) => [...prev, { role: "user", content: text }]);
    }
    setInput("");
    setOptions([]);
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sid, message: text }),
      });
      const data = await res.json();

      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.assistant_message, options: data.options || [] },
      ]);
      setAnimatingIdx(messages.length + (isInitial ? 0 : 1));
      setOptions(data.options || []);
      setStage(data.stage);
      if (data.booking_id) setBookingId(data.booking_id);
      if (data.google_cal_link) setGoogleCalLink(data.google_cal_link);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Something went wrong. Please try again." },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleOptionClick = (option) => {
    sendMessage(option);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(input);
    }
  };

  const startNewBooking = async () => {
    setMessages([]);
    setOptions([]);
    setBookingId(null);
    setGoogleCalLink(null);
    setStage("greeting");
    const res = await fetch(`${API_BASE}/api/session`, { method: "POST" });
    const data = await res.json();
    setSessionId(data.session_id);
    await sendMessage("Hi", data.session_id);
  };

  const changeLanguage = async (lang) => {
    setLanguage(lang);
    setShowLangPicker(false);
    if (sessionId) {
      await fetch(`${API_BASE}/api/language`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, language: lang }),
      });
    }
  };

  const isFinished = stage === "completed" || stage === "cancelled";

  return (
    <div style={styles.pageWrapper}>
      {/* Background pattern */}
      <div style={styles.bgPattern} />

      <div style={styles.container}>
        {/* Header */}
        <header style={styles.header}>
          <div style={styles.headerLeft}>
            <div style={styles.logoCircle}>
              <span style={{ fontSize: 22 }}>🏥</span>
            </div>
            <div>
              <h1 style={styles.title}>Clinic Assistant</h1>
              <p style={styles.subtitle}>CarePlus Clinic</p>
            </div>
          </div>
          <div style={styles.headerRight}>
            <div style={{ position: "relative" }}>
              <button
                onClick={() => setShowLangPicker(!showLangPicker)}
                style={styles.langButton}
                title="Change language"
              >
                🌐 {LANGUAGES[language]}
              </button>
              {showLangPicker && (
                <div style={styles.langDropdown}>
                  {Object.entries(LANGUAGES).map(([code, name]) => (
                    <button
                      key={code}
                      onClick={() => changeLanguage(code)}
                      style={{
                        ...styles.langOption,
                        backgroundColor: code === language ? THEME.primaryLight : "transparent",
                        fontWeight: code === language ? 700 : 400,
                      }}
                    >
                      {name}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div style={styles.statusDot} />
          </div>
        </header>

        {/* Messages area */}
        <div style={styles.messagesArea}>
          {messages.map((msg, i) => (
            <MessageBubble
              key={i}
              message={msg}
              isAnimating={i === animatingIdx}
              onOptionClick={handleOptionClick}
              isLast={i === messages.length - 1}
              isFinished={isFinished}
            />
          ))}

          {loading && <TypingIndicator />}

          {/* Completion card */}
          {isFinished && bookingId && (
            <div style={styles.completionCard}>
              <div style={styles.completionIcon}>🎉</div>
              <p style={styles.completionText}>Booking <strong>{bookingId}</strong> confirmed</p>
              <div style={styles.completionActions}>
                {googleCalLink && (
                  <a
                    href={googleCalLink}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={styles.calButton}
                  >
                    📅 Add to Google Calendar
                  </a>
                )}
                <a
                  href={`${API_BASE}/api/booking/${bookingId}/ics`}
                  download
                  style={styles.icsButton}
                >
                  📥 Download .ics
                </a>
              </div>
              <button onClick={startNewBooking} style={styles.newBookingBtn}>
                🔄 Start New Session
              </button>
            </div>
          )}

          {isFinished && !bookingId && (
            <div style={{ textAlign: "center", padding: 24 }}>
              <button onClick={startNewBooking} style={styles.newBookingBtn}>
                🔄 Start New Session
              </button>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        {!isFinished && (
          <div style={styles.inputArea}>
            {/* Quick option pills */}
            {options.length > 0 && (
              <div style={styles.optionPills}>
                {options.map((opt, i) => (
                  <button
                    key={i}
                    onClick={() => handleOptionClick(opt)}
                    style={styles.pill}
                    onMouseEnter={(e) => {
                      e.target.style.backgroundColor = THEME.primary;
                      e.target.style.color = "#fff";
                      e.target.style.borderColor = THEME.primary;
                    }}
                    onMouseLeave={(e) => {
                      e.target.style.backgroundColor = THEME.primaryLight;
                      e.target.style.color = THEME.primary;
                      e.target.style.borderColor = THEME.primary;
                    }}
                  >
                    {opt}
                  </button>
                ))}
              </div>
            )}
            <div style={styles.inputRow}>
              <input
                ref={inputRef}
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Type your message..."
                style={styles.textInput}
                disabled={loading}
              />
              <button
                onClick={() => sendMessage(input)}
                disabled={!input.trim() || loading}
                style={{
                  ...styles.sendButton,
                  opacity: !input.trim() || loading ? 0.5 : 1,
                }}
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="22" y1="2" x2="11" y2="13" />
                  <polygon points="22 2 15 22 11 13 2 9 22 2" />
                </svg>
              </button>
            </div>
          </div>
        )}
      </div>

      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;0,9..40,600;0,9..40,700&family=Fraunces:ital,opsz,wght@0,9..144,400;0,9..144,600;0,9..144,700&display=swap');

        * { box-sizing: border-box; margin: 0; padding: 0; }

        @keyframes fadeSlideUp {
          from { opacity: 0; transform: translateY(12px); }
          to   { opacity: 1; transform: translateY(0); }
        }
        @keyframes pulseGlow {
          0%, 100% { box-shadow: 0 0 0 0 rgba(13,110,91,0.3); }
          50%      { box-shadow: 0 0 0 6px rgba(13,110,91,0); }
        }
        @keyframes dotBounce {
          0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
          40%           { transform: scale(1);   opacity: 1; }
        }
        @keyframes shimmer {
          0%   { background-position: -200% 0; }
          100% { background-position: 200% 0;  }
        }
      `}</style>
    </div>
  );
}

// ── Message Bubble ──────────────────────────────────────────────────
function MessageBubble({ message, isAnimating, onOptionClick, isLast, isFinished }) {
  const isUser = message.role === "user";

  return (
    <div
      style={{
        ...styles.messageLine,
        justifyContent: isUser ? "flex-end" : "flex-start",
        animation: isAnimating ? "fadeSlideUp 0.35s ease-out" : "none",
      }}
    >
      {!isUser && (
        <div style={styles.avatar}>
          <span style={{ fontSize: 16 }}>🩺</span>
        </div>
      )}
      <div
        style={{
          ...styles.bubble,
          backgroundColor: isUser ? THEME.userBubble : THEME.botBubble,
          color: isUser ? THEME.userText : THEME.botText,
          borderBottomRightRadius: isUser ? 4 : 18,
          borderBottomLeftRadius: isUser ? 18 : 4,
          boxShadow: isUser ? "none" : THEME.shadow,
          maxWidth: "75%",
        }}
      >
        <MessageContent text={message.content} />
      </div>
    </div>
  );
}

// ── Render markdown-like content ────────────────────────────────────
function MessageContent({ text }) {
  if (!text) return null;
  const lines = text.split("\n");
  return (
    <div>
      {lines.map((line, i) => {
        // Bold: **text**
        const parts = line.split(/(\*\*[^*]+\*\*)/g);
        return (
          <p key={i} style={{ margin: "2px 0", lineHeight: 1.55, fontSize: 14.5 }}>
            {parts.map((part, j) => {
              if (part.startsWith("**") && part.endsWith("**")) {
                return <strong key={j}>{part.slice(2, -2)}</strong>;
              }
              return <span key={j}>{part}</span>;
            })}
          </p>
        );
      })}
    </div>
  );
}

// ── Typing indicator ────────────────────────────────────────────────
function TypingIndicator() {
  return (
    <div style={{ ...styles.messageLine, justifyContent: "flex-start" }}>
      <div style={styles.avatar}>
        <span style={{ fontSize: 16 }}>🩺</span>
      </div>
      <div style={{ ...styles.bubble, backgroundColor: THEME.botBubble, boxShadow: THEME.shadow, padding: "14px 22px" }}>
        <div style={{ display: "flex", gap: 5 }}>
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                backgroundColor: THEME.primary,
                animation: `dotBounce 1.2s ${i * 0.15}s infinite ease-in-out`,
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}

// ── Styles ──────────────────────────────────────────────────────────
const styles = {
  pageWrapper: {
    minHeight: "100vh",
    background: `linear-gradient(145deg, ${THEME.bg} 0%, #E2EDED 50%, #D5E5E0 100%)`,
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    padding: 16,
    fontFamily: "'DM Sans', sans-serif",
    position: "relative",
    overflow: "hidden",
  },
  bgPattern: {
    position: "fixed",
    inset: 0,
    opacity: 0.03,
    backgroundImage: `radial-gradient(circle at 20% 80%, ${THEME.primary} 1px, transparent 1px),
                       radial-gradient(circle at 80% 20%, ${THEME.primary} 1px, transparent 1px),
                       radial-gradient(circle at 50% 50%, ${THEME.accent} 0.5px, transparent 0.5px)`,
    backgroundSize: "60px 60px, 80px 80px, 40px 40px",
    pointerEvents: "none",
  },
  container: {
    width: "100%",
    maxWidth: 520,
    height: "min(92vh, 780px)",
    backgroundColor: THEME.bg,
    borderRadius: 24,
    display: "flex",
    flexDirection: "column",
    overflow: "hidden",
    boxShadow: "0 8px 40px rgba(13,110,91,0.12), 0 2px 8px rgba(0,0,0,0.06)",
    border: `1px solid ${THEME.border}`,
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "16px 20px",
    background: `linear-gradient(135deg, ${THEME.primary} 0%, ${THEME.primaryDark} 100%)`,
    borderBottom: "none",
  },
  headerLeft: {
    display: "flex",
    alignItems: "center",
    gap: 12,
  },
  logoCircle: {
    width: 42,
    height: 42,
    borderRadius: "50%",
    backgroundColor: "rgba(255,255,255,0.18)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    backdropFilter: "blur(4px)",
  },
  title: {
    fontSize: 18,
    fontWeight: 700,
    color: "#fff",
    fontFamily: "'Fraunces', serif",
    letterSpacing: "-0.02em",
  },
  subtitle: {
    fontSize: 11.5,
    color: "rgba(255,255,255,0.72)",
    marginTop: 1,
    fontWeight: 400,
  },
  headerRight: {
    display: "flex",
    alignItems: "center",
    gap: 10,
  },
  langButton: {
    background: "rgba(255,255,255,0.14)",
    border: "1px solid rgba(255,255,255,0.2)",
    borderRadius: 10,
    color: "#fff",
    fontSize: 12,
    padding: "6px 12px",
    cursor: "pointer",
    fontFamily: "'DM Sans', sans-serif",
    fontWeight: 500,
    backdropFilter: "blur(4px)",
  },
  langDropdown: {
    position: "absolute",
    top: "110%",
    right: 0,
    backgroundColor: THEME.surface,
    borderRadius: 12,
    boxShadow: "0 8px 30px rgba(0,0,0,0.15)",
    zIndex: 100,
    overflow: "hidden",
    minWidth: 150,
    border: `1px solid ${THEME.border}`,
  },
  langOption: {
    display: "block",
    width: "100%",
    padding: "10px 16px",
    border: "none",
    textAlign: "left",
    cursor: "pointer",
    fontSize: 13,
    fontFamily: "'DM Sans', sans-serif",
    color: THEME.text,
    transition: "background 0.15s",
  },
  statusDot: {
    width: 10,
    height: 10,
    borderRadius: "50%",
    backgroundColor: "#4ADE80",
    animation: "pulseGlow 2s infinite",
  },
  messagesArea: {
    flex: 1,
    overflowY: "auto",
    padding: "20px 16px",
    display: "flex",
    flexDirection: "column",
    gap: 6,
  },
  messageLine: {
    display: "flex",
    alignItems: "flex-end",
    gap: 8,
    marginBottom: 4,
  },
  avatar: {
    width: 32,
    height: 32,
    borderRadius: "50%",
    backgroundColor: THEME.primaryLight,
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
    border: `1.5px solid ${THEME.border}`,
  },
  bubble: {
    padding: "12px 16px",
    borderRadius: 18,
    wordBreak: "break-word",
  },
  inputArea: {
    padding: "12px 16px 16px",
    borderTop: `1px solid ${THEME.border}`,
    backgroundColor: THEME.surface,
  },
  optionPills: {
    display: "flex",
    flexWrap: "wrap",
    gap: 8,
    marginBottom: 10,
  },
  pill: {
    padding: "8px 16px",
    borderRadius: 20,
    border: `1.5px solid ${THEME.primary}`,
    backgroundColor: THEME.primaryLight,
    color: THEME.primary,
    fontSize: 13,
    fontWeight: 600,
    cursor: "pointer",
    fontFamily: "'DM Sans', sans-serif",
    transition: "all 0.2s ease",
    whiteSpace: "nowrap",
  },
  inputRow: {
    display: "flex",
    gap: 8,
    alignItems: "center",
  },
  textInput: {
    flex: 1,
    padding: "12px 16px",
    borderRadius: 14,
    border: `1.5px solid ${THEME.border}`,
    fontSize: 14.5,
    fontFamily: "'DM Sans', sans-serif",
    outline: "none",
    backgroundColor: THEME.bg,
    color: THEME.text,
    transition: "border-color 0.2s",
  },
  sendButton: {
    width: 44,
    height: 44,
    borderRadius: 14,
    border: "none",
    background: `linear-gradient(135deg, ${THEME.primary}, ${THEME.primaryDark})`,
    cursor: "pointer",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
    transition: "opacity 0.2s, transform 0.1s",
  },
  completionCard: {
    margin: "16px 0",
    padding: 24,
    backgroundColor: THEME.surface,
    borderRadius: 18,
    boxShadow: THEME.shadow,
    textAlign: "center",
    border: `1.5px solid ${THEME.primary}22`,
  },
  completionIcon: {
    fontSize: 40,
    marginBottom: 8,
  },
  completionText: {
    fontSize: 15,
    color: THEME.text,
    marginBottom: 16,
  },
  completionActions: {
    display: "flex",
    flexWrap: "wrap",
    gap: 10,
    justifyContent: "center",
    marginBottom: 14,
  },
  calButton: {
    display: "inline-flex",
    alignItems: "center",
    gap: 6,
    padding: "10px 18px",
    borderRadius: 12,
    backgroundColor: "#4285F4",
    color: "#fff",
    fontSize: 13,
    fontWeight: 600,
    textDecoration: "none",
    fontFamily: "'DM Sans', sans-serif",
    transition: "transform 0.1s",
  },
  icsButton: {
    display: "inline-flex",
    alignItems: "center",
    gap: 6,
    padding: "10px 18px",
    borderRadius: 12,
    backgroundColor: THEME.primaryLight,
    color: THEME.primary,
    fontSize: 13,
    fontWeight: 600,
    textDecoration: "none",
    fontFamily: "'DM Sans', sans-serif",
    border: `1.5px solid ${THEME.primary}33`,
  },
  newBookingBtn: {
    padding: "12px 28px",
    borderRadius: 14,
    border: "none",
    background: `linear-gradient(135deg, ${THEME.accent}, #E55A2B)`,
    color: "#fff",
    fontSize: 14,
    fontWeight: 600,
    cursor: "pointer",
    fontFamily: "'DM Sans', sans-serif",
    transition: "transform 0.1s",
  },
};
