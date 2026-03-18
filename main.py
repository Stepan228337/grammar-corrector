import logging
import asyncio
import aiohttp
import os
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from config import Config
import uvicorn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

Config.validate()

app = FastAPI()
templates = Jinja2Templates(directory="templates")

SYSTEM_PROMPT = "Ты профессиональный корректор русского языка. Исправь все грамматические, пунктуационные и орфографические ошибки в тексте. Сохрани исходный смысл. Верни ТОЛЬКО исправленный текст, без комментариев и пояснений."

async def check_grammar(text: str) -> str:
    headers = {
        "Authorization": f"Bearer {Config.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://localhost:8000",
        "X-Title": "Grammar Corrector"
    }
    
    payload = {
        "model": Config.DEFAULT_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text}
        ],
        "temperature": 0.1,
        "max_tokens": 2000
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    result = data["choices"][0]["message"]["content"]
                    return result
                else:
                    error_text = await response.text()
                    logger.error(f"API error {response.status}: {error_text[:200]}")
                    return f"Ошибка API: {response.status}"
                    
    except asyncio.TimeoutError:
        logger.error("Request timeout")
        return "Превышено время ожидания ответа от нейросети"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"Ошибка при обращении к нейросети"

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        "index.html", 
        {
            "request": request, 
            "max_length": Config.MAX_TEXT_LENGTH
        }
    )

@app.post("/check", response_class=HTMLResponse)
async def check_text(request: Request, text: str = Form(...)):
    if len(text) > Config.MAX_TEXT_LENGTH:
        return templates.TemplateResponse(
            "index.html", 
            {
                "request": request, 
                "error": f"Текст слишком длинный! Максимум {Config.MAX_TEXT_LENGTH} символов",
                "original_text": text,
                "max_length": Config.MAX_TEXT_LENGTH
            }
        )
    
    try:
        corrected = await check_grammar(text)
        return templates.TemplateResponse(
            "index.html", 
            {
                "request": request, 
                "corrected_text": corrected,
                "original_text": text,
                "max_length": Config.MAX_TEXT_LENGTH
            }
        )
    except Exception as e:
        logger.error(f"Error processing text: {e}")
        return templates.TemplateResponse(
            "index.html", 
            {
                "request": request, 
                "error": "Произошла ошибка при обработке текста",
                "original_text": text,
                "max_length": Config.MAX_TEXT_LENGTH
            }
        )

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    host = "0.0.0.0"
    
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    print("\n" + "="*50)
    print("✅ САЙТ ЗАПУЩЕН!")
    print("="*50)
    print(f"📱 Локальный доступ: http://localhost:{port}")
    print(f"📱 Доступ в сети: http://{local_ip}:{port}")
    print("="*50 + "\n")
    
    uvicorn.run(app, host=host, port=port)