import os, re, requests, streamlit as st

st.title("ATHENA")
chat = st.session_state.setdefault("chat", [])
for x in chat: st.chat_message(x["role"]).write(x["content"])
m = st.chat_input("Talk to me, Boss")
if not m: st.stop()
st.chat_message("user").write(m)
chat.append({"role": "user", "content": m})

notes = open("notes.md").read()[-1500:] if os.path.exists("notes.md") else ""
style = "You are Athena, a sharp, witty, warm female companion. Be casual and brief. Call the user Boss. No emojis, lists or links. Your recent research notes: " + notes
extra = {"tools": [{"type": "browser_search"}], "tool_choice": "required"} if m.lower().startswith("search") else {}
r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + st.secrets["GROQ_API_KEY"]}, json={"model": "openai/gpt-oss-120b", "messages": [{"role": "system", "content": style}] + chat[-5:], **extra}, timeout=90).json()
a = re.sub("【.*?】", "", r["choices"][0]["message"]["content"]) if "choices" in r else "Sorry Boss, I hit a problem. Try again in a minute."
chat.append({"role": "assistant", "content": a})
st.chat_message("assistant").write(a)

v = requests.post("https://api.fish.audio/v1/tts", headers={"Authorization": "Bearer " + st.secrets["FISH_API_KEY"], "model": "s3-pro-free"}, json={"text": a[:500], "reference_id": "fb43143e46f44cc6ad7d06230215bab6", "format": "mp3"}, timeout=60)
st.audio(v.content, format="audio/mp3", autoplay=True) if v.ok else st.caption("Voice is unavailable right now.")
