// The chat page: send the message to POST /chat, show the reply.
const messages = document.getElementById("messages");
const form = document.getElementById("form");
const input = document.getElementById("input");
const send = document.getElementById("send");
const newChat = document.getElementById("new-chat");

const GREETING = "Assalam-o-Alaikum! I am Zara. Ask me about our menu, prices or timings, in English or Roman Urdu.";
let sessionId = null; // the server's name for this conversation

function addMessage(text, kind) {
  const bubble = document.createElement("div");
  bubble.className = `message ${kind}`;
  bubble.dir = "auto"; // Urdu script is written right to left
  bubble.textContent = text; // textContent, never innerHTML: text from outside must not run as HTML
  messages.append(bubble);
  messages.scrollTop = messages.scrollHeight;
  return bubble;
}

function startChat() {
  sessionId = null;
  messages.replaceChildren();
  addMessage(GREETING, "bot");
  input.focus();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || send.disabled) return;

  addMessage(text, "user");
  input.value = "";
  send.disabled = newChat.disabled = true;
  const waiting = addMessage("...", "bot");
  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "");
    sessionId = data.session_id;
    waiting.textContent = data.reply;
  } catch (error) {
    waiting.className = "message error";
    waiting.textContent = error.message || "Something went wrong. Please try again.";
  }
  send.disabled = newChat.disabled = false;
  messages.scrollTop = messages.scrollHeight;
  input.focus();
});

newChat.addEventListener("click", startChat);
startChat();
