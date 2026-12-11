import os, re, glob, math, base64, random, requests, streamlit as st

st.set_page_config(page_title="ATHENA")
st.markdown("<style>.stApp{background:#04070d}header,footer,#MainMenu{visibility:hidden}</style>", unsafe_allow_html=True)
pic = base64.b64encode(open(glob.glob("*.jpg")[0], "rb").read()).decode()

def face(mode, secs=0):
    a1 = {"idle": "breathe 4s ease-in-out infinite", "think": "breathe 1.2s ease-in-out infinite", "talk": "talk 0.5s ease-in-out " + str(math.ceil(secs / 0.5))}[mode]
    a2 = {"idle": "none", "think": "spin 12s linear infinite", "talk": "sway 1s ease-in-out " + str(math.ceil(secs))}[mode]
    css = "@keyframes breathe{50%{transform:scale(1.03);box-shadow:0 0 60px #f33}}@keyframes talk{0%,100%{transform:scale(1)}50%{transform:scale(1.08);box-shadow:0 0 90px #f44}}@keyframes spin{to{transform:rotate(360deg)}}@keyframes sway{25%{transform:rotate(4deg)}75%{transform:rotate(-4deg)}}"
    return "<style>" + css + "</style><div style='width:300px;height:300px;margin:30px auto;border-radius:50%;overflow:hidden;box-shadow:0 0 40px #c22;animation:" + a1 + "'><img src='data:image/jpeg;base64," + pic + "' style='width:100%;height:100%;object-fit:cover;animation:" + a2 + "'></div><!--" + str(random.random()) + "-->"

holder = st.empty()
holder.markdown(face("idle"), unsafe_allow_html=True)
m = st.chat_input("Talk to me, Boss")
if not m: st.stop()
holder.markdown(face("think"), unsafe_allow_html=True)

chat = st.session_state.setdefault("chat", [])
chat.append({"role": "user", "content": m})
notes = open("notes.md").read()[-1500:] if os.path.exists("notes.md") else ""
style = "You are Athena, a sharp, witty, warm female companion. Be casual and brief, one to three sentences. Call the user Boss. No emojis, lists or links, because your words are spoken aloud. Your recent research notes: " + notes
extra = {"tools": [{"type": "browser_search"}], "tool_choice": "required"} if m.lower().startswith("search") else {}
r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + st.secrets["GROQ_API_KEY"]}, json={"model": "openai/gpt-oss-120b", "messages": [{"role": "system", "content": style}] + chat[-5:], **extra}, timeout=90).json()
a = re.sub("【.*?】", "", r["choices"][0]["message"]["content"]) if "choices" in r else "Sorry Boss, I hit a problem. Try again in a minute."
chat.append({"role": "assistant", "content": a})

v = requests.post("https://api.fish.audio/v1/tts", headers={"Authorization": "Bearer " + st.secrets["FISH_API_KEY"], "model": "s3-pro-free"}, json={"text": a[:500], "reference_id": "fb43143e46f44cc6ad7d06230215bab6", "format": "mp3"}, timeout=60)
holder.markdown(face("talk", len(v.content) / 16000 if v.ok else 3), unsafe_allow_html=True)
st.audio(v.content, format="audio/mp3", autoplay=True) if v.ok else st.write(a)
