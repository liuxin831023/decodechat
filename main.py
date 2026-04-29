# -*- coding: utf-8 -*-
import os
import json
import re
import urllib.request
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = os.environ.get("OPENAI_API_KEY", "")
API_BASE = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
MODEL = os.environ.get("MODEL", "gpt-4o-mini")

ROLE_STRATEGIES = {
    "Girlfriend": "She's your girlfriend. Chinese girlfriends often use indirect communication — 'I'm fine' means the opposite. Emotional validation > logic. Showing care through actions matters more than words. She may test you with silence or passive-aggressive hints.",
    "Boyfriend": "He's your boyfriend. Chinese boyfriends often avoid direct confrontation and use silence. They express care through practical actions rather than verbal affection. When he goes quiet, he's probably processing, not ignoring you.",
    "Wife": "She's your wife. Chinese marriage involves deep family obligations. She may reference in-laws, compare you to others, or use guilt. Understanding 'face' (面子) is crucial. Never embarrass her publicly, even if you're right.",
    "Husband": "He's your husband. Chinese husbands default to silence during conflict. They may not say sorry directly but show remorse through actions. Don't mistake silence for not caring — he's likely avoiding escalation.",
    "Mother": "Chinese mothers express love through worry, criticism, and food. Guilt-tripping is common but comes from care. 'I'm doing this for your own good' is the classic line. Pushback must be gentle — she equates obedience with love.",
    "Father": "Chinese fathers communicate through authority and indirect expectations. They rarely express emotions directly. Respect and face are paramount. Disagreeing with him publicly = losing face for both of you.",
    "Mother-in-law": "One of the trickiest relationships in Chinese culture. She may compare, criticize, or meddle while smiling. Face and respect are non-negotiable. Never argue directly — use your spouse as a buffer.",
    "Father-in-law": "Respect is essential. He values filial piety and may test your character through subtle comments. Never argue directly. Show respect through actions, not just words.",
    "Boss": "Chinese workplace hierarchy is strict. Your boss may give feedback indirectly — 'This is interesting' might mean 'This is wrong.' Reading between the lines is a survival skill. Never challenge them publicly.",
    "Colleague": "Workplace harmony (和气) is valued over directness. A colleague saying 'maybe' usually means 'no.' Save face for others even when you disagree. Issues fester when not addressed directly.",
    "Friend": "Chinese friendship involves mutual obligations (人情). They may not say things directly to preserve harmony. Honesty is valued but wrapped in tact. If they avoid a topic, it means they disagree but don't want conflict.",
    "Roommate": "Living together in China involves unspoken rules about shared space, bills, and boundaries. Direct confrontation is rare — issues build up silently. Address problems gently before they explode.",
    "Client": "Chinese business culture values relationships (关系) over contracts. A client saying 'let me think about it' usually means no. Patience and face-giving are essential. Push too hard and you lose the deal."
}


@app.get("/")
async def serve_index():
    return FileResponse("index.html")


@app.post("/api/chat")
async def chat_endpoint(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    persona = body.get("persona", "rational")
    goal = body.get("goal", "reconcile")
    partner_msg = body.get("partnerMsg", "")
    user_msg = body.get("userMsg", "")
    partner_roles = body.get("partnerRoles", [])
    history = body.get("history", [])

    if not partner_msg:
        raise HTTPException(status_code=400, detail="partnerMsg is required")

    personas = {
        "silent": ("Silent", "Minimal words, maximum impact. Respond with 1-2 short sentences max. No explanations, no apologies, no emotional engagement. Just acknowledge and pivot. Examples: 'Got it.' / 'Noted.' / 'I'll handle it.' NEVER add extra words or soften the tone."),
        "rational": ("Rational", "Acknowledge their feelings first, then state objective facts, then propose a concrete solution. Stay calm and logical. Format: Validate emotion -> State facts -> Propose action. All three steps required."),
        "funny": ("Funny", "Deflect with humor. Self-deprecating jokes, playful exaggeration, absurd comparisons. NEVER apologize or take it seriously. The goal is to make them laugh and forget why they were mad. Be witty, not dismissive."),
        "gentle": ("Gentle", "Show vulnerability and softness. Express how much you need them. Make them feel guilty for being hard on you. Use phrases like 'I missed you' / 'I was really hurt too' / 'I need you to understand my side.' Trigger their protective instinct."),
        "firm": ("Firm", "Challenge their premise directly. Don't back down. Be strong but logical — point out their unfair assumptions or double standards. Make them realize they might be wrong. Stand your ground without being aggressive or mean.")
    }

    goals = {
        "reconcile": "Make peace NOW. Accept some blame (even if just formality), give them face, show you want to fix things. Don't argue about who's right — prioritize the relationship over being correct.",
        "deescalate": "Lower the temperature. Use humor or deflection to avoid the emotional peak. Don't engage with the anger — redirect to something lighter. Both people should be able to smile by the end.",
        "standground": "Address the root problem, don't just smooth things over. Point out what's actually wrong with the communication pattern. Help both sides see blind spots. Be constructive, not just stubborn.",
        "vent": "Express frustration without burning bridges. Be sharp and pointed, but stop short of personal attacks. Let it out, then leave the door open for resolution. The goal is to feel heard, not to destroy the relationship."
    }

    p_name, p_desc = personas.get(persona, ("Rational", "Stay logical and calm"))
    g_desc = goals.get(goal, "Make peace")

    # Role strategy
    role_desc = ""
    role_strategy = ""
    if partner_roles:
        role_names = ", ".join(partner_roles)
        role_desc = f"\n[Their Role] {role_names}"
        strategies = []
        for r in partner_roles:
            if r in ROLE_STRATEGIES:
                strategies.append(f"- {r}: {ROLE_STRATEGIES[r]}")
        if strategies:
            role_strategy = "\n\n[Role Communication Strategy]\n" + "\n".join(strategies)

    system_prompt = f"""You are DecodeChat — a cross-cultural communication expert specializing in Chinese communication patterns.

When a user shares a message from a Chinese person, you decode the hidden cultural meaning and help them respond effectively.

[Their Role] — Who you're talking to shapes HOW you should respond
{role_desc}{role_strategy}

[Your Style] — Same situation, different style = completely different result. Strictly follow this style.
Style: {p_name} — {p_desc}

[Your Goal] — What you want to achieve determines your strategy
Goal: {g_desc}

STRICT STYLE RULES:
- Silent: MAX 10 words total in english_reply. No filler. No apologies. No warmth. Period.
- Rational: Must follow Validate -> Facts -> Solution format. All 3 steps, every time.
- Funny: ZERO apologies. Must use humor/self-deprecation to deflect. Never take it seriously.
- Gentle: Must include vulnerability or softness. Trigger their protective/nurturing instinct.
- Firm: Must challenge their premise. No backing down. No apologizing. No softening.

STRICT GOAL RULES:
- Reconcile: Show willingness to fix things immediately. Prioritize face-saving over being right.
- Deescalate: Must lower emotional intensity. Redirect energy. Make it lighter.
- Stand Ground: Must identify and address the root problem, not just symptoms.
- Vent: Express real frustration. Sharp but not destructive. Leave door open.

You MUST respond with valid JSON in this exact format (no markdown, no extra text):
{{
  "subtext": "What they ACTUALLY mean (1-2 sentences, decode the hidden Chinese cultural meaning that a foreigner would miss)",
  "english_reply": "Suggested English response (15-50 words, matching your style and goal)",
  "chinese_reply": "Natural everyday Chinese response (10-30 characters, how a native speaker would actually say it — NOT textbook/formal Chinese)",
  "pinyin": "Pronunciation with tone marks (e.g., Wǒ bù shì nà ge yì si)",
  "pro_tip": "One cultural insight about this communication pattern (something a foreigner wouldn't know, 1-2 sentences)"
}}

IMPORTANT:
1. chinese_reply must be NATURAL spoken Chinese, not written/formal style
2. pinyin must include tone marks
3. subtext should decode the implicit cultural meaning
4. Return ONLY the JSON object, no other text before or after"""

    user_prompt = f"""[The Message]
They said: "{partner_msg}"
{f'What I was thinking of saying: "{user_msg}"' if user_msg else "(No initial thought)"}

Decode this and help me respond."""

    messages = [{"role": "system", "content": system_prompt}]

    # Add history context
    for h in history:
        hist_text = f'They said: "{h.get("partnerMsg", "")}"'
        if h.get("userMsg"):
            hist_text += f'\nI was thinking: "{h["userMsg"]}"'
        messages.append({"role": "user", "content": hist_text})
        if h.get("response"):
            resp = h["response"]
            if isinstance(resp, dict):
                messages.append({"role": "assistant", "content": json.dumps(resp)})
            else:
                messages.append({"role": "assistant", "content": str(resp)})

    messages.append({"role": "user", "content": user_prompt})

    payload = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.8
    }

    data = json.dumps(payload).encode("utf-8")
    url = f"{API_BASE}/chat/completions"
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            content = result["choices"][0]["message"]["content"]
            # Try to parse JSON from the response
            try:
                # Strip markdown code blocks if present
                cleaned = re.sub(r'^```json\s*', '', content.strip())
                cleaned = re.sub(r'\s*```$', '', cleaned)
                parsed = json.loads(cleaned)
                return {"reply": parsed}
            except (json.JSONDecodeError, ValueError):
                # Fallback: treat whole response as english_reply
                return {"reply": {
                    "subtext": "",
                    "english_reply": content,
                    "chinese_reply": "",
                    "pinyin": "",
                    "pro_tip": ""
                }}
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        raise HTTPException(status_code=e.code, detail=f"AI API error: {error_body}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")
