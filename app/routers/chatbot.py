from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Car, ChatSession, ChatMessage, CustomerLead
from pydantic import BaseModel
import os, uuid, json, re

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

_openai_client = None

def get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import AsyncOpenAI
        _openai_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _openai_client


class ChatRequest(BaseModel):
    message: str
    session_token: str | None = None


def extract_json_from_text(text: str) -> dict | None:
    """
    Robustly extract the JSON object after LEAD_DATA: even if the model
    adds extra text, newlines, or wraps in triple-backticks.
    Uses brace-counting so nested structures are handled correctly.
    """
    if "LEAD_DATA:" not in text:
        return None
    after = text.split("LEAD_DATA:", 1)[1].strip()
    # Strip markdown code fences if present
    after = re.sub(r"^```(?:json)?\s*", "", after).strip()
    # Find the opening brace
    start = after.find("{")
    if start == -1:
        return None
    depth = 0
    for i, ch in enumerate(after[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                json_str = after[start:i + 1]
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    # Try fixing common AI mistakes: single quotes, trailing commas
                    json_str = re.sub(r",\s*}", "}", json_str)
                    json_str = json_str.replace("'", '"')
                    try:
                        return json.loads(json_str)
                    except Exception:
                        return None
    return None


def build_system_prompt(cars: list) -> str:
    all_cars = "\n".join([
        f"  - {c.car_name} {c.model} | ₹{c.price:,.0f} | {'Available' if c.availability_status == 'Yes' else 'Sold Out'}"
        for c in cars
    ]) or "  (No cars in inventory yet)"

    return f"""You are AutoBot, the friendly AI sales assistant for our car showroom.

CARS IN SHOWROOM:
{all_cars}

YOUR GOALS (follow in order):
1. Greet warmly and ask what kind of car they are looking for
2. Ask about: budget range (in rupees), fuel preference (petrol/diesel/electric/CNG), primary use (city/highway/family), transmission preference (manual/automatic)
3. Recommend 2-3 matching AVAILABLE cars from the list above with price highlights
4. Answer any questions about EMI, insurance, test drives, or features
5. Collect the customer's NAME and PHONE NUMBER (ask naturally in conversation)
6. Once you have collected at least name and phone, you MUST append the following block at the very end of your reply — on a new line, no extra text after it:

LEAD_DATA:{{"name":"<full name>","phone":"<phone number>","email":"<email or empty string>","budget":<number or null>,"preferred_brand":"<brand or empty>","preferred_fuel":"<fuel type or empty>","notes":"<brief summary of requirements>"}}

IMPORTANT RULES:
- Only suggest cars from the showroom list — never make up models
- budget must be a plain number (e.g. 500000) or null — never a string
- Keep responses under 150 words and conversational
- Reply in the same language as the customer (English/Malayalam/Hindi)
- Do NOT output LEAD_DATA until you actually have the customer's real name and phone
- Do NOT use placeholder text like "..." in the LEAD_DATA values
"""


@router.post("/chat")
async def chat(req: ChatRequest, db: Session = Depends(get_db)):
    # Get or create session
    session = None
    if req.session_token:
        session = db.query(ChatSession).filter(
            ChatSession.session_token == req.session_token
        ).first()

    if not session:
        session = ChatSession(session_token=str(uuid.uuid4()))
        db.add(session)
        db.commit()
        db.refresh(session)

    # Save user message
    db.add(ChatMessage(session_id=session.id, role="user", content=req.message))
    db.commit()

    # Build full conversation history
    history = db.query(ChatMessage).filter(
        ChatMessage.session_id == session.id
    ).order_by(ChatMessage.created_at).all()

    messages = [{"role": m.role, "content": m.content} for m in history]
    cars = db.query(Car).all()

    # Call OpenAI
    try:
        response = await get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": build_system_prompt(cars)}] + messages,
            max_tokens=400,
            temperature=0.7
        )
        reply = response.choices[0].message.content.strip()
    except Exception as e:
        reply = "Sorry, I'm having trouble connecting right now. Please try again in a moment! 😊"

    lead_saved = False
    lead_updated = False

    # ── Robustly extract LEAD_DATA ──────────────────────────────────────────
    lead_data = extract_json_from_text(reply)

    if lead_data:
        # Strip LEAD_DATA block from the reply shown to user
        clean_reply = reply.split("LEAD_DATA:")[0].strip()

        # Validate we got real data (not placeholders)
        name  = (lead_data.get("name") or "").strip()
        phone = (lead_data.get("phone") or "").strip()

        has_real_data = (
            name and name not in ("...", "<full name>", "") and
            phone and phone not in ("...", "<phone number>", "")
        )

        if has_real_data:
            reply = clean_reply + "\n\n✅ Thank you! I've passed your details to our sales team. They'll contact you shortly!"

            # Check if lead already exists for this session
            existing = db.query(CustomerLead).filter(
                CustomerLead.session_id == session.id
            ).first()

            budget_raw = lead_data.get("budget")
            budget_val = None
            if budget_raw is not None:
                try:
                    budget_val = float(str(budget_raw).replace(",", "").replace("₹", "").strip())
                except Exception:
                    budget_val = None

            if not existing:
                lead = CustomerLead(
                    session_id=session.id,
                    name=name,
                    phone=phone,
                    email=(lead_data.get("email") or "").strip(),
                    budget=budget_val,
                    preferred_brand=(lead_data.get("preferred_brand") or "").strip(),
                    preferred_fuel=(lead_data.get("preferred_fuel") or "").strip(),
                    notes=(lead_data.get("notes") or "").strip(),
                    status="new"
                )
                db.add(lead)
                db.commit()
                lead_saved = True
            else:
                # Update existing lead with any new info
                if name:  existing.name = name
                if phone: existing.phone = phone
                email = (lead_data.get("email") or "").strip()
                if email: existing.email = email
                if budget_val: existing.budget = budget_val
                brand = (lead_data.get("preferred_brand") or "").strip()
                if brand: existing.preferred_brand = brand
                fuel = (lead_data.get("preferred_fuel") or "").strip()
                if fuel: existing.preferred_fuel = fuel
                notes = (lead_data.get("notes") or "").strip()
                if notes: existing.notes = notes
                db.commit()
                lead_updated = True
        else:
            # AI sent LEAD_DATA but with placeholder values — don't save, keep asking
            reply = clean_reply

    # Save assistant reply
    db.add(ChatMessage(session_id=session.id, role="assistant", content=reply))
    db.commit()

    return JSONResponse({
        "reply": reply,
        "session_token": session.session_token,
        "lead_saved": lead_saved,
        "lead_updated": lead_updated
    })
