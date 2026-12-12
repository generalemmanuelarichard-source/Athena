import re, time, requests, pandas as pd, streamlit as st
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
URL = "https://api.groq.com/openai/v1/chat/completions"
BAD = ("example.", "domain.com", "yourname", "sentry", "wixpress", "name@", "email@", "user@", "test@", "noreply", "no-reply", "@2x", "shopify.com")

def mx_ok(d):
    try:
        import dns.resolver
        dns.resolver.resolve(d, "MX", lifetime=5)
        return True
    except Exception as e:
        return type(e).__name__ not in ("NXDOMAIN", "NoAnswer")

def get(u):
    try:
        return requests.get(u, headers=UA, timeout=15)
    except Exception:
        return None

def grab(u):
    base = "/".join((u if u.startswith("http") else "https://" + u).split("/")[:3])
    page = requests.get(base, headers=UA, timeout=15).text
    low = page.lower()
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[\s\S]*?</\1>", " ", page)))[:3500]
    raw = [e for e in set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]*[a-z]", page)) if not e.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"))]
    mails = [e for e in raw if not any(b in e.lower() for b in BAD) and mx_ok(e.split("@")[1])][:4]
    prices, handle = [], ""
    try:
        pj = requests.get(base + "/products.json?limit=50", headers=UA, timeout=15).json()["products"]
        prices = sorted(float(p["variants"][0]["price"]) for p in pj)
        handle = pj[0]["handle"]
    except Exception:
        pass
    found = []
    codes = []
    for p in ["/policies/refund-policy", "/pages/refund-policy", "/pages/returns", "/pages/return-policy", "/pages/refund"]:
        x = get(base + p)
        codes.append(x.status_code if x else 0)
    if all(c == 404 for c in codes) and "refund" not in low and "return" not in low:
        found.append(("no refund or returns page", "five common policy addresses all returned not found, and the homepage never mentions refunds or returns"))
    if 'type="email"' not in low and "newsletter" not in low and "klaviyo" not in low and "subscribe" not in low:
        found.append(("no email signup on the homepage", "no email form or newsletter text found on the homepage"))
    if handle:
        pr = get(base + "/products/" + handle)
        pl = pr.text.lower() if pr else ""
        if pl and not any(k in pl for k in ["judge.me", "loox", "yotpo", "stamped", "reviews.io", "okendo", "trustpilot", "rating", "review"]):
            found.append(("no customer reviews on product pages", "no review app or rating found on the product page " + handle))
    return base, text, mails, prices, found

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
            base, text, mails, prices, found = grab(u)
            med = prices[len(prices) // 2] if prices else 0
            if found:
                prob, ev = found[0]
                guide = "VERIFIED PROBLEM (checked by code): " + prob + ". Evidence: " + ev + ". Mention only this problem."
            else:
                prob, ev = "none verified", ""
                guide = "NO verified problem. Do not claim any problem. Write a friendly, curious email that asks one question about how they get customers or handle reviews and returns."
            p = "You are helping write outreach to an online store. STORE: " + base + ". Work out the STORE's own country from its currency, shipping, address, language and domain. The sender's location must never be used for this. Median product price in the store's currency (0 unknown): " + str(med) + ". Products seen: " + str(len(prices)) + ". Homepage text: " + text + ". " + guide + " Reply with ONLY a JSON object with these keys: country (the store's country), tz (IANA timezone of the store's country, like America/New_York), rev_month_usd (honest monthly revenue estimate in USD as a plain number, low if the store looks new or thin), gain_pct (realistic percent sales lift from fixing the problem, plain number from 3 to 15), subject (under 8 words, includes the store name), email (under 90 words, casual, written by Emmanuel in first person, starts with Hi and the store name, says he is a Shopify specialist based in Lagos, uses careful words like could or may and never usually or guaranteed, does NOT mention any price, offers a free 3-point mini review of their store, asks one yes or no question such as: Want me to send it over?, and ends with: If this isn't relevant, just reply no and I won't email again. Never invent facts, results or clients)."
            j = ask(p)
            rev = float(field(j, "rev_month_usd") or 0)
            gain = rev * float(field(j, "gain_pct") or 5) / 100
            low = max(150, round(gain * 0.15, -1))
            high = max(low + 100, round(gain * 0.30, -1))
            price = "$" + str(int(low)) + " to $" + str(int(high)) + " (share after they reply)"
            rows.append({"store": base, "country": field(j, "country"), "best_time": when(field(j, "tz")), "est_monthly_sales_usd": int(rev), "verified_problem": prob, "price": price, "valid_emails": ", ".join(mails) or "NONE FOUND", "subject": field(j, "subject"), "email": field(j, "email")})
        except Exception as e:
            rows.append({"store": u, "verified_problem": "could not open this store"})
        bar.progress((i + 1) / len(urls))
        time.sleep(12)
    bar.empty()
    cols = ["store", "country", "best_time", "est_monthly_sales_usd", "verified_problem", "price", "valid_emails"]
    df = pd.DataFrame(rows)
    st.dataframe(df[[c for c in cols if c in df]])
    for r in rows:
        with st.expander(r["store"]):
            st.write(r.get("subject", ""))
            st.write(r.get("email", ""))
    st.download_button("Download CSV", df.to_csv(index=False), "leads.csv")
    return rows
