"""
agent_no_sdk.py - עוזר הגדרות Windows, גרסה **בלי SDK**.

הכל נכתב ידנית: בקשות HTTP, הגדרת הכלים ב-JSON, לולאת האייג'נט,
הרצת הכלים והחזרת התוצאות למודל.

כל מקום ששונה מהגרסה עם SDK מסומן בבאנר:  >>> [DIFF n/6]
אותו מספר מופיע גם ב-agent_with_sdk.py, כדי שאפשר יהיה להשוות זה מול זה.

הרצה:
    set ANTHROPIC_API_KEY=...
    python agent_no_sdk.py
"""

import os
import time

import requests  # <-- ספריית HTTP כללית, לא ספרייה של Anthropic

from tools import (
    GET_SYSTEM_INFO_DESCRIPTION,
    MODEL,
    OPEN_SETTINGS_DESCRIPTION,
    SETTINGS_PAGES,
    SYSTEM_PROMPT,
    get_system_info,
    open_settings_page,
)


# ######################################################################
# >>> [DIFF 1/6] חיבור ל-API
# >>> בלי SDK: אנחנו בונים לבד את הכתובת, את כל הכותרות (headers)
# >>> וקוראים את מפתח ה-API בעצמנו. טעות בשם כותרת = שגיאה 400/401.
# ######################################################################
API_URL = "https://api.anthropic.com/v1/messages"
API_KEY = os.environ.get("ANTHROPIC_API_KEY")
if not API_KEY:
    raise SystemExit("חסר משתנה הסביבה ANTHROPIC_API_KEY")

HEADERS = {
    "x-api-key": API_KEY,
    "anthropic-version": "2026-10-21",  # גרסת ה-API - חובה בכל בקשה
    "anthropic-beta": "server-side-fallback-2026-07-01",  # מאפשר את fallbacks למטה
    "content-type": "application/json",
}


# ######################################################################
# >>> [DIFF 2/6] הגדרת הכלים
# >>> בלי SDK: כותבים ידנית JSON Schema לכל כלי (שם, תיאור, פרמטרים, סוגים),
# >>> ובנוסף מילון שממפה שם כלי -> פונקציה. שני דברים שצריך לשמור מסונכרנים.
# ######################################################################
TOOLS = [
    {
        "name": "open_settings_page",
        "description": OPEN_SETTINGS_DESCRIPTION,
        "input_schema": {
            "type": "object",
            "properties": {
                "page": {
                    "type": "string",
                    "enum": list(SETTINGS_PAGES),
                    "description": "שם הדף לפתיחה",
                }
            },
            "required": ["page"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_system_info",
        "description": GET_SYSTEM_INFO_DESCRIPTION,
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

TOOL_FUNCTIONS = {
    "open_settings_page": open_settings_page,
    "get_system_info": get_system_info,
}


# ######################################################################
# >>> [DIFF 3/6] שליחת בקשה + ניסיונות חוזרים
# >>> בלי SDK: בונים לבד את גוף הבקשה (JSON), שולחים POST, בודקים קוד סטטוס,
# >>> ומממשים לבד ניסיון חוזר כשהשרת עמוס (429) או בשגיאת שרת (5xx).
# ######################################################################
def call_api(messages: list) -> dict:
    body = {
        "model": MODEL,
        "max_tokens": 16000,
        "system": SYSTEM_PROMPT,
        "tools": TOOLS,
        "messages": messages,
        "output_config": {"effort": "low"},  # משימה פשוטה - מספיק מאמץ נמוך
        "fallbacks": "default",  # אם המודל מסרב, השרת מנסה מודל חלופי
    }

    for attempt in range(3):
        try:
            resp = requests.post(API_URL, headers=HEADERS, json=body, timeout=120)
        except requests.ConnectionError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
            continue

        if resp.status_code == 429 or resp.status_code >= 500:
            if attempt == 2:
                resp.raise_for_status()
            wait = float(resp.headers.get("retry-after", 2 ** attempt))
            time.sleep(wait)
            continue

        resp.raise_for_status()  # 400/401/404 - אין טעם לנסות שוב
        return resp.json()  # מילון (dict) גולמי, בלי טיפוסים

    raise RuntimeError("לא אמור להגיע לכאן")


# ######################################################################
# >>> [DIFF 5/6] הרצת כלי והחזרת tool_result
# >>> בלי SDK: מחפשים את הפונקציה לפי השם, מריצים עם הפרמטרים שהמודל שלח,
# >>> ובונים ידנית בלוק tool_result עם אותו tool_use_id. בשגיאה - is_error.
# ######################################################################
def execute_tool(block: dict) -> dict:
    func = TOOL_FUNCTIONS.get(block["name"])
    try:
        if func is None:
            raise ValueError(f"כלי לא מוכר: {block['name']}")
        result = func(**block["input"])
        return {"type": "tool_result", "tool_use_id": block["id"], "content": result}
    except Exception as exc:
        return {
            "type": "tool_result",
            "tool_use_id": block["id"],
            "content": f"שגיאה: {exc}",
            "is_error": True,
        }


# ######################################################################
# >>> [DIFF 4/6] לולאת האייג'נט - הלב של ההבדל
# >>> בלי SDK: אנחנו כותבים את הלולאה:
# >>>   1. שולחים את השיחה למודל
# >>>   2. אם stop_reason == "tool_use" - מריצים את הכלים שביקש
# >>>   3. מוסיפים לשיחה את תשובת המודל ואת תוצאות הכלים
# >>>   4. חוזרים ל-1, עד שהמודל מסיים בלי לבקש כלים
# ######################################################################
def run_agent_turn(history: list) -> str:
    while True:
        response = call_api(history)

        # שומרים את כל תוכן התשובה כמו שהוא (כולל בלוקים של thinking)
        history.append({"role": "assistant", "content": response["content"]})

        if response["stop_reason"] == "tool_use":
            tool_results = [
                execute_tool(block)
                for block in response["content"]
                if block["type"] == "tool_use"
            ]
            # כל התוצאות חוזרות יחד בהודעת user אחת
            history.append({"role": "user", "content": tool_results})
            continue  # חוזרים למודל עם התוצאות

        if response["stop_reason"] == "refusal":
            return "מצטער, לא אוכל לעזור בבקשה הזאת."

        # ##############################################################
        # >>> [DIFF 6/6] קריאת התשובה
        # >>> בלי SDK: התשובה היא dict, ניגשים בסוגריים: block["type"], block["text"]
        # ##############################################################
        return "\n".join(b["text"] for b in response["content"] if b["type"] == "text")


def main() -> None:
    print("עוזר הגדרות Windows (בלי SDK). כתוב שאלה, או Enter ריק ליציאה.")
    history: list = []  # כל השיחה נשמרת כאן, כדי שהמודל יזכור מה נאמר קודם

    while True:
        question = input("\nאתה: ").strip()
        if not question:
            break
        turn_start = len(history)
        history.append({"role": "user", "content": question})
        try:
            print("\nעוזר:", run_agent_turn(history))
        except requests.HTTPError as exc:
            print(f"\n[שגיאת API] {exc.response.status_code}: {exc.response.text[:300]}")
            del history[turn_start:]  # הסבב נכשל - מוחקים אותו כדי לא לשבור את השיחה
        except requests.ConnectionError:
            print("\n[אין חיבור לאינטרנט]")
            del history[turn_start:]


if __name__ == "__main__":
    main()
