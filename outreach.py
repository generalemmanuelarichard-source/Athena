import re, time, requests, pandas as pd, streamlit as st
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
URL = "https://api.groq.com/openai/v1/chat/completions"

def grab(u):
    base = "/".join((u if u.startswith("http") else "https://" + u).split("/")[:3])
    page = requests.get(base, headers=UA, timeout=15).text
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[\s\S]*?</\1>", " ", page)))[:3500]
    mails = [e for e in set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]*[a-z]", page)) if not e.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"))][:4]
    prices = []
    try:
        pj = requests.get(base + "/products.json?limit=50", headers=UA, timeout=15).json()["products"]
        prices = sorted(float(p["variants"][0]["price"]) for p in pj)
    except Exception:
        pass
    return base, text, mails, prices

def ask(prompt):
    for i in range(3):
        r = requests.post(URL, headers={"Authorization": "Bearer " + st.secrets["GROQ_API_KEY"]}, json={"model": "openai/gpt-oss-120b", "messages": [{"role": "user", "content": prompt}], "temperature": 0.4}, timeout=90)
        if r.ok:
            return r.json()["choices"][0]["message"]["content"]
        time.sleep(30)
    return ""

def when(tz):
    try:
        z = ZoneInfo(tz)
        t = datetime.now(z).replace(hour=10, minute=0, second=0, microsecond=0)
        while t < datetime.now(z) or t.weekday() > 4:
            t += timedelta(days=1)
        return t.strftime("%a %d %b 10:00") + " " + tz
    except Exception:
        return "unknown"

def field(j, k):
    m = re.search('"' + k + r'"\s*:\s*("(?:[^"\\]|\\.)*"|[\d.]+)', j)
    if not m:
        return ""
    v = m.group(1)
    return v[1:-1].replace("\\n", "\n").replace('\\"', '"') if v.startswith('"') else v

def research(raw):
    urls = list(dict.fromkeys(re.sub(r"[.,;)]+$", "", u) for u in re.findall(r"[\w-]+(?:\.[\w-]+)+(?:/\S*)?", raw)))[:10]
    bar = st.progress(0, "Athena is studying the stores...")
    rows = []
    for i, u in enumerate(urls):
        try:
            base, text, mails, prices = grab(u)
            med = prices[len(prices) // 2] if prices else 0
            p = "You are a sharp Shopify growth analyst helping Emmanuel, a Shopify specialist in Lagos, find stores he can help. STORE: " + base + ". Median product price in the store's own currency (0 means unknown): " + str(med) + ". Products seen: " + str(len(prices)) + ". Emails found: " + str(mails) + ". Homepage text: " + text + ". Reply with ONLY a JSON object with these keys: country (best guess from currency, shipping, address, language, domain), tz (IANA timezone like America/New_York), country_basis (short), rev_month_usd (honest estimate of monthly revenue in USD as a plain number, based on price level, catalog size and polish; use a low number if the store looks new or thin), problem (the single biggest fixable problem hurting sales, only one you have evidence for), evidence (what you saw), gain_pct (realistic percent sales increase from fixing it, a plain number from 3 to 20), subject (under 8 words, includes the store name), email (under 110 words, casual first person from Emmanuel, names the one problem and the evidence, says in plain words what fixing it could do for them without promising numbers, includes the exact text {PRICE} where his price range goes, asks one yes or no question, and ends with: If this isn't relevant, just reply no and I won't email again. Never invent facts, results or clients)."
            j = ask(p)
            rev = float(field(j, "rev_month_usd") or 0)
            gain = rev * float(field(j, "gain_pct") or 5) / 100
            low = max(25, round(gain * 0.10, -1))
            high = max(low + 25, round(gain * 0.20, -1))
            price = "$" + str(int(low)) + " to $" + str(int(high))
            rows.append({"store": base, "country": field(j, "country"), "best_time": when(field(j, "tz")), "est_monthly_sales_usd": int(rev), "problem": field(j, "problem"), "price": price, "emails": ", ".join(mails), "subject": field(j, "subject"), "email": field(j, "email").replace("{PRICE}", price)})
        except Exception as e:
            rows.append({"store": u, "problem": "could not open this store"})
        bar.progress((i + 1) / len(urls))
        time.sleep(12)
    bar.empty()
    cols = ["store", "country", "best_time", "est_monthly_sales_usd", "price", "problem", "emails"]
    df = pd.DataFrame(rows)
    st.dataframe(df[[c for c in cols if c in df]])
    for r in rows:
        with st.expander(r["store"]):
            st.write(r.get("subject", ""))
            st.write(r.get("email", ""))
    st.download_button("Download CSV", df.to_csv(index=False), "leads.csv")
    return rows
