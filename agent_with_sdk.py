"""
agent_with_sdk.py - עוזר הגדרות Windows, גרסה **עם SDK**.

משתמש ב-SDK הרשמי של Anthropic (החבילה anthropic) וב-Tool Runner שלו:
ה-SDK בונה את ה-JSON של הכלים, מריץ את לולאת האייג'נט, מפעיל את הכלים
ומחזיר את התוצאות למודל בעצמו.

כל מקום ששונה מהגרסה בלי SDK מסומן בבאנר:  >>> [DIFF n/6]
אותו מספר מופיע גם ב-agent_no_sdk.py, כדי שאפשר יהיה להשוות זה מול זה.

הרצה:
    set ANTHROPIC_API_KEY=...
    python agent_with_sdk.py
"""

from typing import Literal

import anthropic
from anthropic import beta_tool

import tools
from tools import (
    GET_SYSTEM_INFO_DESCRIPTION,
    MODEL,
    OPEN_SETTINGS_DESCRIPTION,
    SETTINGS_PAGES,
    SYSTEM_PROMPT,
)


# ######################################################################
# >>> [DIFF 1/6] חיבור ל-API
# >>> עם SDK: שורה אחת. ה-SDK יודע את הכתובת ואת הכותרות, וקורא לבד
# >>> את ANTHROPIC_API_KEY ממשתני הסביבה.
# ######################################################################
client = anthropic.Anthropic()


# ######################################################################
# >>> [DIFF 2/6] הגדרת הכלים
# >>> עם SDK: הדקורטור @beta_tool בונה את ה-JSON Schema לבד מתוך
# >>> חתימת הפונקציה (שמות פרמטרים וסוגים). Literal הופך ל-enum.
# >>> אין מילון שם -> פונקציה: ה-SDK יודע איזו פונקציה להריץ.
# ######################################################################
PageName = Literal[tuple(SETTINGS_PAGES)]  # רשימת הדפים המותרים, כמו enum ב-JSON


@beta_tool(description=OPEN_SETTINGS_DESCRIPTION)
def open_settings_page(page: PageName) -> str:
    """
    Args:
        page: שם הדף לפתיחה
    """
    return tools.open_settings_page(page)


@beta_tool(description=GET_SYSTEM_INFO_DESCRIPTION)
def get_system_info() -> str:
    return tools.get_system_info()


# ######################################################################
# >>> [DIFF 3/6] שליחת בקשה + ניסיונות חוזרים
# >>> עם SDK: אין פונקציית call_api בכלל. ה-SDK בונה את גוף הבקשה,
# >>> בודק את קוד הסטטוס, ומנסה שוב לבד (ברירת מחדל: 2 ניסיונות חוזרים)
# >>> בשגיאות 429/5xx ובבעיות חיבור.
# ######################################################################


# ######################################################################
# >>> [DIFF 4/6] לולאת האייג'נט - הלב של ההבדל
# >>> עם SDK: אין while ואין בדיקת stop_reason == "tool_use".
# >>> tool_runner שולח, מריץ כלים, מחזיר תוצאות וחוזר - עד שהמודל מסיים.
# >>> כל איטרציה של ה-for מחזירה הודעה אחת של המודל.
# ######################################################################
def run_agent_turn(history: list) -> str:
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        tools=[open_settings_page, get_system_info],
        messages=list(history),
        output_config={"effort": "low"},  # משימה פשוטה - מספיק מאמץ נמוך
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # אם המודל מסרב, השרת מנסה מודל חלופי
    )

    final_message = None
    for message in runner:
        # ה-runner מנהל את השיחה בתוך הסבב הזה. כדי שהסבב הבא (שאלה חדשה) יזכור
        # מה קרה, שומרים גם אנחנו את ההודעות. generate_tool_call_response
        # מחזיר את תוצאות הכלים שה-runner ממילא שולח - הכלים לא רצים פעמיים.
        history.append(message.to_param())
        tool_results = runner.generate_tool_call_response()
        if tool_results:
            history.append(tool_results)
        final_message = message

    # ##################################################################
    # >>> [DIFF 5/6] הרצת כלי והחזרת tool_result
    # >>> עם SDK: אין פונקציה execute_tool. ה-runner מריץ את הכלי, בונה את
    # >>> בלוק ה-tool_result עם ה-id הנכון, ואם הכלי זרק חריגה - מסמן
    # >>> is_error ושולח את הודעת השגיאה למודל. כל זה קרה בתוך ה-for למעלה.
    # ##################################################################

    if final_message.stop_reason == "refusal":
        return "מצטער, לא אוכל לעזור בבקשה הזאת."

    # ##################################################################
    # >>> [DIFF 6/6] קריאת התשובה
    # >>> עם SDK: התשובה היא אובייקט עם טיפוסים, ניגשים בנקודה: block.type, block.text
    # >>> (ה-IDE משלים שמות ומתריע על טעויות כתיב)
    # ##################################################################
    return "\n".join(b.text for b in final_message.content if b.type == "text")


def main() -> None:
    print("עוזר הגדרות Windows (עם SDK). כתוב שאלה, או Enter ריק ליציאה.")
    history: list = []  # כל השיחה נשמרת כאן, כדי שהמודל יזכור מה נאמר קודם

    while True:
        question = input("\nאתה: ").strip()
        if not question:
            break
        turn_start = len(history)
        history.append({"role": "user", "content": question})
        try:
            print("\nעוזר:", run_agent_turn(history))
        # עם SDK יש מחלקות שגיאה מוכנות לכל מקרה, במקום לבדוק קודי סטטוס ידנית
        except anthropic.APIStatusError as exc:
            print(f"\n[שגיאת API] {exc.status_code}: {exc.message[:300]}")
            del history[turn_start:]  # הסבב נכשל - מוחקים אותו כדי לא לשבור את השיחה
        except anthropic.APIConnectionError:
            print("\n[אין חיבור לאינטרנט]")
            del history[turn_start:]


if __name__ == "__main__":
    main()
