import os
import json
import re
from typing import List, Dict, Any
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# Optional OpenAI-compatible client setup
API_KEY = st.secrets.get("OPENAI_API_KEY", os.getenv("OPENAI_API_KEY", "")).strip()
BASE_URL = st.secrets.get("OPENAI_BASE_URL", os.getenv("OPENAI_BASE_URL", "")).strip() or None
MODEL_NAME = st.secrets.get("OPENAI_MODEL", os.getenv("OPENAI_MODEL", "gpt-4o-mini")).strip()

client = None
if API_KEY:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    except Exception:
        client = None


# -----------------------------
# Pre-Seeded Pakistani Profiles
# -----------------------------
SEED_PROFILES: List[Dict[str, Any]] = [
    {
        "id": "p1",
        "name": "Bilal",
        "age": 25,
        "city": "Sukkur",
        "mode": "Dosti / Mehfil",
        "verified": True,
        "interests": ["Chai", "Python & AI", "Stargazing", "Cricket"],
        "bio": "Electronics grad building small AI tools and looking for late-night chai or weekend cricket buddies in Sukkur.",
        "venue": "Tamasee / Family Cafe, Sukkur",
    },
    {
        "id": "p2",
        "name": "Hira",
        "age": 24,
        "city": "Sukkur",
        "mode": "Dosti / Mehfil",
        "verified": True,
        "interests": ["Books", "Chai", "Photography", "Psychology"],
        "bio": "Love quiet reading sessions, Urdu/English literature, and relaxed weekend coffee/chai circles.",
        "venue": "Local Book & Chai Spot, Sukkur",
    },
    {
        "id": "p3",
        "name": "Usman",
        "age": 27,
        "city": "Lahore",
        "mode": "Dosti / Mehfil",
        "verified": True,
        "interests": ["Startups", "Chess", "Anime", "Running"],
        "bio": "Remote developer in Lahore trying to make real offline friends beyond work screens.",
        "venue": "Liberty / Gulberg Family Cafe, Lahore",
    },
    {
        "id": "p4",
        "name": "Zainab",
        "age": 26,
        "city": "Karachi",
        "mode": "Nikkah / Serious",
        "verified": True,
        "interests": ["Family Values", "Travel", "Cooking", "Poetry"],
        "bio": "Looking for a respectful, emotionally mature partner with clear marriage intentions and family involvement.",
        "venue": "Family-Approved Public Lounge, Karachi",
    },
    {
        "id": "p5",
        "name": "Hamza",
        "age": 26,
        "city": "Islamabad",
        "mode": "Dosti / Mehfil",
        "verified": True,
        "interests": ["Hiking", "Tech", "Board Games", "Chai"],
        "bio": "New to Islamabad; keen on weekend trail walks, board games, or small group meetups.",
        "venue": "F-7 / F-6 Family Cafe, Islamabad",
    },
]

TOXIC_PATTERNS = [
    r"\b(nude|nudes|sex|hookup|nsfw|explicit)\b",
    r"\b(bitch|slut|idiot|stupid|harass|threat)\b",
    r"(03\d{9}|\+923\d{9})",  # Blocks unsolicited phone numbers in early chat
]


# -----------------------------
# AI Engines (LLM + Safe Fallback)
# -----------------------------
def compute_compatibility(user_profile: Dict[str, Any], target: Dict[str, Any]) -> Dict[str, Any]:
    """Calculates compatibility score and reason using LLM if available, else interest/city overlap."""
    user_interests = {x.lower() for x in user_profile.get("interests", [])}
    target_interests = {x.lower() for x in target.get("interests", [])}
    shared = sorted(user_interests.intersection(target_interests))

    same_city = user_profile.get("city", "").lower() == target.get("city", "").lower()
    base_score = min(96, 55 + len(shared) * 12 + (15 if same_city else 0))

    if client:
        try:
            prompt = (
                "Compare two users on Mulaaqat, a Pakistani social and serious matchmaking app, and return strictly JSON "
                'with keys "score" (integer 50-99) and "reason" (one concise sentence).\n'
                f"User A: {json.dumps(user_profile)}\nUser B: {json.dumps(target)}"
            )
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
            )
            text = resp.choices[0].message.content.strip()
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                return {
                    "score": int(parsed.get("score", base_score)),
                    "reason": str(parsed.get("reason", f"Shared interests: {', '.join(shared) or 'curated vibe match'}.")),
                }
        except Exception:
            pass

    city_note = f"both in {target['city']}" if same_city else f"across {user_profile['city']} & {target['city']}"
    shared_note = f"shared love for {', '.join(shared)}" if shared else "complementary hobbies and calm vibe"
    return {
        "score": base_score,
        "reason": f"Matched {city_note} with {shared_note}.",
    }


def moderate_message(text: str) -> Dict[str, Any]:
    """Screens messages for harassment, explicit content, or premature phone-number spam."""
    cleaned = text.strip()
    if not cleaned:
        return {"safe": False, "reason": "Message cannot be empty."}

    for pat in TOXIC_PATTERNS:
        if re.search(pat, cleaned, flags=re.IGNORECASE):
            return {
                "safe": False,
                "reason": "Blocked by Mulaaqat Safety Guardrail: keep chats respectful and avoid sharing phone numbers early.",
            }

    if client:
        try:
            prompt = (
                "You are a safety moderator for Mulaaqat, a culturally respectful social app in Pakistan. "
                "Check if the message contains harassment, sexual/explicit content, scams, or abuse. "
                'Reply strictly as JSON: {"safe": true/false, "reason": "short explanation"}.\n'
                f"Message: {cleaned}"
            )
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
            )
            raw = resp.choices[0].message.content.strip()
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception:
            pass

    return {"safe": True, "reason": "Passed Mulaaqat safety check."}


def generate_icebreakers(user_profile: Dict[str, Any], target: Dict[str, Any]) -> List[str]:
    """Generates respectful, culturally natural conversation starters."""
    shared = list(set(user_profile.get("interests", [])).intersection(set(target.get("interests", []))))
    topic = shared[0] if shared else (target.get("interests", ["chai"])[0])

    if client:
        try:
            prompt = (
                "Generate 3 short, friendly, culturally appropriate conversation starters (English or light Roman Urdu) "
                f"for two people in Pakistan on Mulaaqat connecting for {target['mode']}. "
                f"Person 1 interests: {user_profile.get('interests')}. "
                f"Person 2 ({target['name']}, {target['city']}) bio: {target['bio']}. "
                'Return strictly as a JSON list of 3 strings.'
            )
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.6,
            )
            raw = resp.choices[0].message.content.strip()
            match = re.search(r"\[.*\]", raw, re.DOTALL)
            if match:
                items = json.loads(match.group(0))
                if isinstance(items, list) and len(items) >= 3:
                    return [str(x) for x in items[:3]]
        except Exception:
            pass

    return [
        f"Assalam-o-Alaikum {target['name']}! Saw you're into {topic}—what's your go-to spot in {target['city']}?",
        f"Hey {target['name']}, would you be up for a casual group chai or hobby meetup around {topic}?",
        f"Hi {target['name']}! Your Mulaaqat card stood out—what's one thing you've been enjoying lately?",
    ]


# -----------------------------
# Session State Initialization
# -----------------------------
st.set_page_config(page_title="Mulaaqat — Meaningful Local Connections", page_icon="🤝", layout="centered")

if "me" not in st.session_state:
    st.session_state.me = {
        "name": "Faraz",
        "age": 27,
        "city": "Sukkur",
        "mode": "Dosti / Mehfil",
        "verified": True,
        "interests": ["Chai", "Python & AI", "Stargazing", "Books"],
        "bio": "Building practical AI projects and looking for genuine local friends for chai, books, and ideas.",
    }

if "feed_index" not in st.session_state:
    st.session_state.feed_index = 0

if "matches" not in st.session_state:
    st.session_state.matches = []

if "chats" not in st.session_state:
    st.session_state.chats = {}


# -----------------------------
# UI Layout
# -----------------------------
st.title("🤝 Mulaaqat")
st.caption("Where real conversations begin — AI-moderated local meetups & meaningful connections across Pakistan")

with st.sidebar:
    st.header("Your Mulaaqat Profile")
    name = st.text_input("Name", value=st.session_state.me["name"])
    age = st.number_input("Age", min_value=18, max_value=65, value=st.session_state.me["age"])
    city = st.selectbox("City", ["Sukkur", "Karachi", "Lahore", "Islamabad", "Hyderabad"], index=0)
    mode = st.selectbox("Active Mode", ["Dosti / Mehfil", "Nikkah / Serious"], index=0)
    interests_raw = st.text_input("Interests (comma-separated)", value=", ".join(st.session_state.me["interests"]))
    bio = st.text_area("Short Bio", value=st.session_state.me["bio"], height=80)
    verified = st.toggle("ID / Selfie Trust Verified", value=st.session_state.me["verified"])

    if st.button("Save Profile", use_container_width=True):
        st.session_state.me = {
            "name": name.strip() or "Guest",
            "age": int(age),
            "city": city,
            "mode": mode,
            "verified": verified,
            "interests": [x.strip() for x in interests_raw.split(",") if x.strip()],
            "bio": bio.strip(),
        }
        st.session_state.feed_index = 0
        st.success("Profile updated!")

    st.divider()
    st.info(
        f"**AI Engine Status:** {'Live LLM (' + MODEL_NAME + ')' if client else 'Demo Fallback Mode (Zero API key needed)'}"
    )

tab_discover, tab_matches, tab_safety_test = st.tabs(["🔍 Discover", "💬 Mulaaqats & Chat", "🛡️ AI Safety Sandbox"])


# -----------------------------
# Tab 1: Discover Cards
# -----------------------------
with tab_discover:
    filtered_profiles = [
        p for p in SEED_PROFILES
        if p["mode"] == st.session_state.me["mode"]
    ] or SEED_PROFILES

    idx = st.session_state.feed_index % len(filtered_profiles)
    candidate = filtered_profiles[idx]
    compat = compute_compatibility(st.session_state.me, candidate)

    with st.container(border=True):
        col_a, col_b = st.columns([3, 1])
        with col_a:
            badge = "✅ Verified" if candidate["verified"] else "Unverified"
            st.subheader(f"{candidate['name']}, {candidate['age']} · {candidate['city']}")
            st.caption(f"Mode: **{candidate['mode']}** | Trust: **{badge}**")
        with col_b:
            st.metric("AI Vibe Match", f"{compat['score']}%")

        st.write(candidate["bio"])
        st.write("**Interests:** " + " · ".join(f"`{tag}`" for tag in candidate["interests"]))
        st.caption(f"💡 **Why matched:** {compat['reason']}")
        st.caption(f"📍 **Suggested Safe Spot:** {candidate['venue']}")

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("⏭️ Pass", use_container_width=True):
            st.session_state.feed_index += 1
            st.rerun()
    with c2:
        if st.button("🤝 Request Mulaaqat", type="primary", use_container_width=True):
            if candidate["id"] not in [m["id"] for m in st.session_state.matches]:
                st.session_state.matches.append(candidate)
                st.session_state.chats[candidate["id"]] = [
                    {
                        "sender": "Mulaaqat AI",
                        "text": f"It's a Mulaaqat with {candidate['name']}! Suggested safe public venue: {candidate['venue']}.",
                    }
                ]
            st.session_state.feed_index += 1
            st.toast(f"Mulaaqat connected with {candidate['name']}!")
            st.rerun()
    with c3:
        if st.button("Next Profile ➡️", use_container_width=True):
            st.session_state.feed_index += 1
            st.rerun()


# -----------------------------
# Tab 2: Matches & Meetups
# -----------------------------
with tab_matches:
    if not st.session_state.matches:
        st.write("No active Mulaaqats yet. Tap **🤝 Request Mulaaqat** in **Discover** to start a safe chat.")
    else:
        selected_match = st.selectbox(
            "Choose a connection",
            options=st.session_state.matches,
            format_func=lambda m: f"{m['name']} ({m['city']} · {m['mode']})",
        )

        st.subheader(f"Chat with {selected_match['name']}")
        st.caption(f"Safe Meetup Idea: **{selected_match['venue']}**")

        # AI Icebreakers
        if st.button("✨ Generate AI Icebreakers"):
            st.session_state["last_icebreakers"] = generate_icebreakers(st.session_state.me, selected_match)

        for starter in st.session_state.get("last_icebreakers", []):
            st.code(starter, language=None)

        # Chat history
        chat_log = st.session_state.chats.get(selected_match["id"], [])
        for msg in chat_log:
            with st.chat_message("assistant" if msg["sender"] != st.session_state.me["name"] else "user"):
                st.write(f"**{msg['sender']}:** {msg['text']}")

        outgoing = st.chat_input("Type a respectful message...")
        if outgoing:
            verdict = moderate_message(outgoing)
            if verdict.get("safe"):
                chat_log.append({"sender": st.session_state.me["name"], "text": outgoing})
                st.session_state.chats[selected_match["id"]] = chat_log
                st.rerun()
            else:
                st.error(verdict.get("reason", "Message blocked by safety filter."))


# -----------------------------
# Tab 3: AI Safety Sandbox
# -----------------------------
with tab_safety_test:
    st.subheader("Live AI Moderation & Trust Demo")
    st.write("Test how Mulaaqat blocks harassment, explicit terms, or premature phone-number drops during your mentor pitch.")
    sample_test = st.text_input(
        "Test a message against the guardrail",
        value="Hey let's meet, my number is 03001234567",
    )
    if st.button("Run Safety Check"):
        res = moderate_message(sample_test)
        if res.get("safe"):
            st.success(f"SAFE: {res.get('reason')}")
        else:
            st.warning(f"BLOCKED: {res.get('reason')}")
