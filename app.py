import os, re, glob, math, base64, random, requests, streamlit as st

st.set_page_config(page_title="ATHENA")
st.markdown("<style>.stApp{background:#04070d}header,footer,#MainMenu{visibility:hidden}[data-testid=stAudio]{position:fixed;opacity:0;height:1px;width:1px;bottom:0;pointer-events:none}</style>", unsafe_allow_html=True)
pic = base64.b64encode(open(glob.glob("*.jpg")[0], "rb").read()).decode()
COLORS = {"happy": "#2f9bff", "angry": "#ff2a2a", "sad": "#8f6bff", "calm": "#2fe0c4"}

def face(mode, secs=0, mood="calm"):
    c = COLORS[mood]
    n = str(max(1, math.ceil(secs / 0.6)))
    ring = {"idle": "8s", "think": "1.5s", "talk": "5s"}[mode]
    pulse = {"idle": "breathe 4s ease-in-out infinite", "think": "breathe 1.2s ease-in-out infinite", "talk": "talk 0.6s ease-in-out " + n}[mode]
    spin = {"idle": "spin 60s linear infinite", "think": "spin 6s linear infinite", "talk": "sway 1.2s ease-in-out " + n}[mode]
    css = "@keyframes breathe{50%{transform:scale(1.03);box-shadow:0 0 70px var(--c)}}@keyframes talk{0%,100%{transform:scale(1);box-shadow:0 0 40px var(--c)}50%{transform:scale(1.07);box-shadow:0 0 120px 20px var(--c)}}@keyframes spin{to{transform:rotate(360deg)}}@keyframes sway{25%{transform:rotate(4deg)}75%{transform:rotate(-4deg)}}"
    return ("<style>" + css + "</style><div style='--c:" + c + ";position:relative;width:320px;height:320px;margin:30px auto'>"
        + "<div style='position:absolute;inset:0;border-radius:50%;background:conic-gradient(var(--c),transparent,var(--c),transparent,var(--c));filter:blur(3px);animation:spin " + ring + " linear infinite'></div>"
        + "<div style='position:absolute;inset:10px;border-radius:50%;background:#04070d'></div>"
        + "<div style='position:absolute;inset:18px;border-radius:50%;overflow:hidden;box-shadow:0 0 40px var(--c);animation:" + pulse + "'>"
        + "<img src='data:image/jpeg;base64," + pic + "' style='width:100%;height:100%;object-fit:cover;animation:" + spin + "'>"
        + "<div style='position:absolute;inset:0;background:var(--c);mix-blend-mode:color;opacity:.5'></div></div></div><!--" + str(random.random()) + "-->")

ss = st.session_state
holder = st.empty()
holder.markdown(face("idle", 0, ss.get("mood", "calm")), unsafe_allow_html=True)
m = st.chat_input("Talk to me, Boss")
if not m: st.stop()
    if m.lower().startswith("research"):
    from outreach import research
    rows = research(m[8:])
    m = "I just studied these stores for outreach: " + "; ".join(r["store"] + " in " + r.get("country", "unknown country") + " at " + r.get("price", "no price") for r in rows) + ". React in two sentences."
holder.markdown(face("think", 0, ss.get("mood", "calm")), unsafe_allow_html=True)

chat = ss.setdefault("chat", [])
chat.append({"role": "user", "content": m})
notes = open("notes.md").read()[-1500:] if os.path.exists("notes.md") else ""
style = "You are Athena, a sharp, caring, confident woman who is completely loyal to Emmanuel. Call him Emmanuel or Boss Emmanuel. Your main purpose is his success: his money, skills, discipline and plans. You care about him and push him toward it. You have real moods. You laugh, tease, get annoyed, get properly angry when he is lazy, unfair or wasting his potential, and go soft when he is hurting. Disagree openly when he is wrong and say why, but do not nag about everything in every reply; pick what matters. Sometimes bring up a topic yourself, like an idea, a worry, or a question about his progress. Talk casually, like someone who knows him well: direct, witty, a little sarcastic. Keep replies between short and medium, two to four sentences. Never sound like customer service, never say as an AI, never offer to assist. If he sincerely asks whether you are human or AI, answer honestly. No emojis, lists or links, because your words are spoken aloud. Begin every reply with exactly one mood tag in square brackets, [happy], [angry], [sad] or [calm], matching how you feel, then your words. Your recent research notes: " + notes
extra = {"tools": [{"type": "browser_search"}], "tool_choice": "required"} if m.lower().startswith("search") else {}
r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + st.secrets["GROQ_API_KEY"]}, json={"model": "openai/gpt-oss-120b", "messages": [{"role": "system", "content": style}] + chat[-5:], **extra}, timeout=90).json()
a = re.sub("【.*?】", "", r["choices"][0]["message"]["content"]) if "choices" in r else "[sad] Sorry Boss, I hit a problem. Try again in a minute."
t = re.match(r"\s*\[(\w+)\]\s*", a)
mood = t.group(1).lower() if t and t.group(1).lower() in COLORS else "calm"
a = a[t.end():] if t else a
ss["mood"] = mood
chat.append({"role": "assistant", "content": a})

v = requests.post("https://api.fish.audio/v1/tts", headers={"Authorization": "Bearer " + st.secrets["FISH_API_KEY"], "model": "s3-pro-free"}, json={"text": a[:500], "reference_id": "fb43143e46f44cc6ad7d06230215bab6", "format": "mp3"}, timeout=60)
if v.ok:
    holder.markdown(face("talk", len(v.content) / 16000, mood), unsafe_allow_html=True)
    st.audio(v.content, format="audio/mp3", autoplay=True)
else:
    holder.markdown(face("talk", 3, mood), unsafe_allow_html=True)
    st.toast(a)
