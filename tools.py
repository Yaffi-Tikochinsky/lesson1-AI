"""
tools.py - קובץ משותף לשני האייג'נטים.

כאן נמצאים הכלים עצמם (מה שקורה במחשב) והוראות המערכת.
הקובץ הזה זהה לגמרי בשתי הגרסאות - אין בו שום הבדל בין SDK לבלי SDK.
ההבדלים נמצאים רק באופן שבו כל אייג'נט "מחבר" את הכלים האלה למודל.
"""

import json
import os
import platform

MODEL = "claude-opus-5-5"

# שם פנימי -> (כתובת ms-settings של Windows, תיאור בעברית)
SETTINGS_PAGES = {
    "display": ("ms-settings:display", "תצוגה: בהירות, קנה מידה (הגדלת הכל), רזולוציה"),
    "text_size": ("ms-settings:easeofaccess-display", "הגדלת גודל הטקסט בלבד"),
    "mouse_pointer": ("ms-settings:easeofaccess-mousepointer", "גודל וצבע סמן העכבר"),
    "magnifier": ("ms-settings:easeofaccess-magnifier", "זכוכית מגדלת"),
    "night_light": ("ms-settings:nightlight", "תאורת לילה (מסך צהבהב בערב)"),
    "sound": ("ms-settings:sound", "צליל: עוצמה, רמקולים ומיקרופון"),
    "bluetooth": ("ms-settings:bluetooth", "Bluetooth ומכשירים (אוזניות, עכבר אלחוטי)"),
    "wifi": ("ms-settings:network-wifi", "רשת אלחוטית Wi-Fi"),
    "printers": ("ms-settings:printers", "מדפסות וסורקים"),
    "mouse": ("ms-settings:mousetouchpad", "עכבר: מהירות, החלפת כפתורים"),
    "date_time": ("ms-settings:dateandtime", "תאריך ושעה"),
    "language": ("ms-settings:regionlanguage", "שפה ואזור, הוספת שפת מקלדת"),
    "power": ("ms-settings:powersleep", "צריכת חשמל ומתי המסך נכבה"),
    "windows_update": ("ms-settings:windowsupdate", "עדכוני Windows"),
}

# רשימת הדפים כטקסט - נכנסת לתיאור הכלי כדי שהמודל ידע מה כל דף עושה
PAGES_HELP = "\n".join(f"- {name}: {desc}" for name, (_, desc) in SETTINGS_PAGES.items())

OPEN_SETTINGS_DESCRIPTION = (
    "פותח דף בהגדרות של Windows. המשתמש מתבקש לאשר לפני הפתיחה.\n"
    "הדפים האפשריים:\n" + PAGES_HELP
)

GET_SYSTEM_INFO_DESCRIPTION = "מחזיר מידע בסיסי על המחשב: גרסת Windows ושם המחשב."

SYSTEM_PROMPT = """אתה עוזר סבלני שעוזר לאנשים מבוגרים ולאנשים שאינם מכירים מחשבים להסתדר עם Windows.

כללים:
- ענה בעברית פשוטה, במשפטים קצרים. בלי מונחים טכניים, ואם אין ברירה - הסבר אותם.
- תן צעד אחד או שניים בכל פעם, לא רשימה ארוכה.
- כשהבקשה קשורה לאחד מדפי ההגדרות שיש לך, השתמש בכלי open_settings_page כדי לפתוח אותו,
  ואחר כך הסבר בקצרה מה ללחוץ בדף שנפתח.
- אם המשתמש סירב לפתיחה, אל תנסה שוב. הסבר במילים איך להגיע לשם לבד.
- אם הבקשה לא קשורה להגדרות שיש לך, הסבר במילים מה לעשות, בלי להמציא כלים.
"""


# ----------------------------------------------------------------------
# הכלים עצמם - פונקציות Python רגילות
# ----------------------------------------------------------------------

def open_settings_page(page: str) -> str:
    """פותח דף הגדרות אחרי אישור של המשתמש."""
    if page not in SETTINGS_PAGES:
        raise ValueError(f"אין דף בשם '{page}'. הדפים האפשריים: {', '.join(SETTINGS_PAGES)}")

    uri, title = SETTINGS_PAGES[page]

    # אישור לפני כל פעולה במחשב
    answer = input(f"\n  [אישור] לפתוח את: {title}? (כ/ל): ").strip().lower()
    if answer not in ("כ", "כן", "y", "yes"):
        return "המשתמש סירב לפתיחת הדף. הדף לא נפתח."

    os.startfile(uri)  # Windows בלבד: פותח את הכתובת כמו לחיצה על קיצור דרך
    return f"הדף '{title}' נפתח על המסך."


def get_system_info() -> str:
    """מידע בסיסי על המחשב, בפורמט JSON."""
    return json.dumps(
        {
            "system": platform.system(),
            "windows_release": platform.release(),
            "windows_version": platform.version(),
            "computer_name": platform.node(),
        },
        ensure_ascii=False,
    )
