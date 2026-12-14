# Streamlit version: serves the same web page and keeps the keys on the server.
import hmac, json, urllib.request, urllib.error
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Vendor Negotiation Simulator", layout="wide")
sim = components.declare_component("sim", path=str(Path(__file__).parent / "frontend"))

def secret(name, default=""):
    try: return st.secrets.get(name, default)
    except Exception: return default

password = secret("APP_PASSWORD")
if not st.session_state.get("ok"):
    typed = st.text_input("Class password", type="password")
    if password and hmac.compare_digest(typed.encode(), password.encode()):
        st.session_state.ok = True
        st.rerun()
    st.stop()

AI = {"claude": (secret("ANTHROPIC_API_KEY"), secret("CLAUDE_MODEL", "claude-haiku-5-5")),
      "gemini": (secret("GEMINI_API_KEY"), secret("GEMINI_MODEL", "gemini-3.8-flash"))}

def post(url, headers, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:300])

def ask(ai, system, user):
    key, model = AI[ai]
    if ai == "claude":
        d = post("https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
                 {"model": model, "max_tokens": 4000, "system": system, "messages": [{"role": "user", "content": user}]})
        return "".join(b["text"] for b in d["content"] if b["type"] == "text")
    d = post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", {"x-goog-api-key": key},
             {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"responseMimeType": "application/json"}})
    return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])

status = {name: {"ready": bool(k), "model": m} for name, (k, m) in AI.items()}
req = sim(status=status, reply=st.session_state.get("reply"), key="sim", default=None)
if req and req["id"] != st.session_state.get("done"):
    st.session_state.done = req["id"]
    try: st.session_state.reply = {"id": req["id"], "text": ask(req["ai"], req["system"], req["user"])}
    except Exception as e: st.session_state.reply = {"id": req["id"], "error": str(e)}
    st.rerun()
