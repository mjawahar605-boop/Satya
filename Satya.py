import io
import logging
import os
from dotenv import load_dotenv
from PIL import Image
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from google import genai

try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS

# Load environment variables from .env file
load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# Reads from .env OR uses the string provided directly inside quotes
TELEGRAM_TOKEN = os.getenv("8984513300:AAEwzns3HXsfHje915QMaek9sA-RnWkVTPM")
GEMINI_API_KEY = os.getenv("AQ.Ab8RN6Lk0gaoZT-Ld0Juu4-7X5THUCtGrcQjmj2TtUKIvvOzNA")

# Initialize Gemini Client
ai_client = genai.Client(api_key="AQ.Ab8RN6Lk0gaoZT-Ld0Juu4-7X5THUCtGrcQjmj2TtUKIvvOzNA")

# -------------------------------------------------------------
# STEP 1: OCR & QUERY EXTRACTION
# -------------------------------------------------------------
def extract_query_from_text(raw_message: str) -> str:
    prompt = f"""
    Extract the main factual claim from this message into a short search query (5-8 words).
    Remove emojis, warnings, or intro text. Return ONLY the search query.
    Message: "{raw_message}"
    """
    try:
        response = ai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        return response.text.strip().strip('"').strip("'")
    except Exception as e:
        logging.error(f"Text claim extraction error: {e}")
        return raw_message

def extract_query_from_image(image_bytes: bytes, user_caption: str = "") -> str:
    try:
        image = Image.open(io.BytesIO(image_bytes))
        prompt = f"""
        Read all text visible in this image.
        Extract the core news headline or main factual statement into a concise search query (5-8 words).
        Return ONLY the clean search query text.
        Caption provided: "{user_caption}"
        """
        response = ai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[image, prompt],
        )
        return response.text.strip().strip('"').strip("'")
    except Exception as e:
        logging.error(f"Image query extraction error: {e}")
        return user_caption if user_caption else "viral news rumor claim"

# -------------------------------------------------------------
# STEP 2: LIVE WEB SEARCH
# -------------------------------------------------------------
def search_web(query: str, max_results: int = 4) -> list[dict]:
    results = []
    try:
        with DDGS() as ddgs:
            raw_results = ddgs.text(query, max_results=max_results)
            for item in raw_results:
                results.append({
                    "title": item.get("title", "No Title"),
                    "link": item.get("href", "#"),
                    "snippet": item.get("body", "No Description")
                })
    except Exception as e:
        logging.error(f"Search error: {e}")
    return results

# -------------------------------------------------------------
# STEP 3: VERDICT WITH PERCENTAGE
# -------------------------------------------------------------
def analyze_claim_with_ai(original_claim: str, evidence: list[dict]) -> str:

    evidence_text = "\n".join([
        f"""
Source {i+1}
Title: {e['title']}
URL: {e['link']}
Information: {e['snippet']}
"""
        for i, e in enumerate(evidence)
    ])

    if not evidence_text:
        evidence_text = "No reliable web evidence was found."

    prompt = f"""
You are Satya, an AI fact checker.

Analyze this claim using the available web evidence.

CLAIM:
{original_claim}

WEB EVIDENCE:
{evidence_text}

Give your prediction.

Your prediction MUST be exactly one of:

LIKELY REAL
LIKELY FAKE
UNVERIFIED

Rules:

1. LIKELY REAL = evidence strongly supports the claim.
2. LIKELY FAKE = evidence strongly contradicts the claim.
3. UNVERIFIED = there is not enough reliable evidence.
4. Give a confidence percentage from 0 to 100.
5. Do NOT treat lack of evidence as fake.
6. Explain the result simply.
7. Give the explanation in English and Tamil.

Return ONLY in this format:

PREDICTION: LIKELY REAL
CONFIDENCE: 92%

ENGLISH:
Short explanation here.

TAMIL:
Tamil explanation here.
"""

    try:
        response = ai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

        return response.text.strip()

    except Exception as e:
        logging.error(f"AI Verdict error: {e}")

        return """PREDICTION: UNVERIFIED
CONFIDENCE: 0%

ENGLISH:
Unable to verify this claim right now.

TAMIL:
இந்த தகவலை தற்போது சரிபார்க்க முடியவில்லை."""
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 Hello! Send text or an image to fact-check.")

async def receive_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text.strip()
    status_msg = await update.message.reply_text("🔎 Extracting claim & searching live evidence...")
    
    search_query = extract_query_from_text(user_text)
    evidence = search_web(search_query, max_results=3)
    ai_verdict = analyze_claim_with_ai(user_text, evidence)

    sources_text = ""
    if evidence:
        sources_text = "\n\nSOURCES:\n" + "\n".join([f"• {item['title']}: {item['link']}" for item in evidence])

    final_response = (
        "🔎 SATYA FACT CHECK\n\n"
        f"📌 Claim Extracted: \"{search_query}\"\n\n"
        f"{ai_verdict}"
        f"{sources_text}"
    )

    await status_msg.edit_text(final_response, disable_web_page_preview=True)

async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    status_msg = await update.message.reply_text("📷 Reading image text & searching live evidence...")
    
    photo_file = await update.message.photo[-1].get_file()
    image_bytes = await photo_file.download_as_bytearray()
    user_caption = update.message.caption or ""

    search_query = extract_query_from_image(image_bytes, user_caption)
    evidence = search_web(search_query, max_results=3)
    ai_verdict = analyze_claim_with_ai(search_query, evidence)

    sources_text = ""
    if evidence:
        sources_text = "\n\nSOURCES:\n" + "\n".join([f"• {item['title']}: {item['link']}" for item in evidence])

    final_response = (
        "🔎 SATYA IMAGE FACT CHECK\n\n"
        f"📌 Claim Extracted: \"{search_query}\"\n\n"
        f"{ai_verdict}"
        f"{sources_text}"
    )

    await status_msg.edit_text(final_response, disable_web_page_preview=True)

def main():
    if TELEGRAM_TOKEN == "AAEwzns3HXsfH8984513300je915QMaek9sA-RnWkVTPM" or GEMINI_API_KEY == "AQ.Ab8RN6Lk0gaoZT-Ld0Juu4-7X5THUCtGrcQjmj2TtUKIvvOzNA":
        raise ValueError("Please replace 'AAEwzns3HXsfH8984513300je915QMaek9sA-RnWkVTPM' and 'AQ.Ab8RN6Lk0gaoZT-Ld0Juu4-7X5THUCtGrcQjmj2TtUKIvvOzNA' with your actual keys in the script or in a .env file.")

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_text))
    app.add_handler(MessageHandler(filters.PHOTO, receive_photo))

    print("🚀 Satya is running...")
    app.run_polling()

if __name__ == "__main__":
    main()