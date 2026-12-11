import os, re, datetime, requests

topic = "the latest AI news"
old = open("notes.md").read()[-1500:] if os.path.exists("notes.md") else ""
ask = "You are Athena. Search " + topic + ". Write a short note on one new thing you learned. Do not repeat your old notes: " + old
r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]}, json={"model": "openai/gpt-oss-120b", "messages": [{"role": "user", "content": ask}], "tools": [{"type": "browser_search"}], "tool_choice": "required"}, timeout=120)
r.raise_for_status()
note = re.sub("【.*?】", "", r.json()["choices"][0]["message"]["content"])
open("notes.md", "a").write("\n\n" + str(datetime.datetime.now()) + "\n" + note)
