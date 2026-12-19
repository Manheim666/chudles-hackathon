"""Prompts and JSON schemas.

The department list is built from the database on every request. That is the
whole trick behind "adding a department needs no retraining": the admin
writes a description, it lands in the system prompt, and the department name
lands in the schema's enum.
"""
from ..models import Department

DOC_TYPES = ["Rəsmi sorğu", "Ərizə", "Şikayət", "Hesab-faktura", "Müqavilə", "Təklif məktubu", "Digər"]
URGENCY = ["Təcili", "Orta", "Adi"]


def department_block(departments: list[Department]) -> str:
    lines = []
    for d in departments:
        kw = f" (açar sözlər: {d.keywords})" if d.keywords else ""
        lines.append(f"- {d.name}: {d.description}{kw}")
    return "\n".join(lines)


def system_prompt(departments: list[Department]) -> str:
    return (
        "Sən universitetin ümumi şöbəsində işləyən təcrübəli kargüzarsan. "
        "Daxil olan rəsmi sənədi oxuyur, əsas sahələri çıxarır və onu icra etməli olan şöbəni seçirsən.\n\n"
        "Şöbələr və onların səlahiyyətləri:\n"
        f"{department_block(departments)}\n\n"
        "Qaydalar:\n"
        "- Yalnız sənəddə yazılanlara əsaslan, heç nə uydurma. Sahə sənəddə yoxdursa null yaz.\n"
        "- Tarixləri YYYY-MM-DD formatında yaz.\n"
        "- evidence: qərarına səbəb olan 2-5 ifadəni sənəddən HƏRFİ-HƏRFİNƏ köçür (dəyişmədən).\n"
        "- summary: 2-3 cümlə, Azərbaycan dilində.\n"
        "- subject: sənədin mövzusu, qısa başlıq (10 sözdən az).\n"
        "- urgency: son tarix yaxındırsa, təhlükəsizlik və ya sağlamlıq məsələsidirsə 'Təcili'."
    )


def extraction_schema(department_names: list[str]) -> dict:
    nullable_str = {"type": ["string", "null"]}
    return {
        "type": "object",
        "properties": {
            "doc_type": {"type": "string", "enum": DOC_TYPES},
            "subject": {"type": "string"},
            "sender": {"type": "string"},
            "outgoing_number": nullable_str,
            "doc_date": nullable_str,
            "deadline": nullable_str,
            "summary": {"type": "string"},
            "department": {"type": "string", "enum": department_names},
            "evidence": {"type": "array", "items": {"type": "string"}},
            "urgency": {"type": "string", "enum": URGENCY},
        },
        "required": ["doc_type", "subject", "sender", "outgoing_number", "doc_date", "deadline",
                     "summary", "department", "evidence", "urgency"],
    }


def derkenar_messages(doc_summary: str, department: str, executor: str, deadline: str | None) -> list[dict]:
    dl = f" Son tarix: {deadline}." if deadline else ""
    return [
        {"role": "system", "content": (
            "Sən rəhbərin adından dərkənar (icra göstərişi) yazırsan. "
            "Dərkənar 1-2 qısa cümlədir, rəsmi üslubda, icraçının adı ilə başlayır və nə edilməli olduğunu deyir. "
            "Yalnız dərkənarın mətnini qaytar, başqa heç nə yazma."
        )},
        {"role": "user", "content": (
            f"Şöbə: {department}\nİcraçı: {executor}\nSənədin xülasəsi: {doc_summary}.{dl}"
        )},
    ]


def derkenar_template(subject: str, executor: str, deadline: str | None) -> str:
    topic = f"«{subject.strip().rstrip('.')}» məsələsini" if subject.strip() else "məsələni"
    due = f" {deadline} tarixinədək" if deadline else ""
    return f"{executor} — {topic} araşdırıb{due} icrasını təmin edin və nəticə barədə məlumat verin."


SEARCH_SYSTEM = (
    "İstifadəçi sənəd axtarışı üçün təbii dildə sorğu yazır. Onu filtr obyektinə çevir. "
    "Sorğuda olmayan sahələri null qoy. status dəyərləri: pending_review (yoxlama gözləyir), "
    "routed (avtomatik göndərilib), sent (təsdiqlənib göndərilib). "
    "text: qalan sərbəst axtarış sözləri (yoxdursa null)."
)


def search_schema(department_names: list[str]) -> dict:
    def nullable_enum(values):
        return {"anyOf": [{"type": "string", "enum": values}, {"type": "null"}]}
    return {
        "type": "object",
        "properties": {
            "department": nullable_enum(department_names),
            "urgency": nullable_enum(URGENCY),
            "status": nullable_enum(["pending_review", "routed", "sent"]),
            "doc_type": nullable_enum(DOC_TYPES),
            "sender_contains": {"type": ["string", "null"]},
            "text": {"type": ["string", "null"]},
        },
        "required": ["department", "urgency", "status", "doc_type", "sender_contains", "text"],
    }
