#!/usr/bin/env python3
"""
Notion Assistent Bot — deine rechte Hand.
Erstellt Tasks, setzt Erinnerungen und gibt täglich ein Briefing.
"""

import os
import sys
import json
import argparse
from datetime import datetime, date, timedelta
from typing import Optional
import requests
from dotenv import load_dotenv

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
TASKS_DB_ID = os.getenv("TASKS_DB_ID")
REMINDERS_DB_ID = os.getenv("REMINDERS_DB_ID")

HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28",
}

BASE_URL = "https://api.notion.com/v1"


# ── Hilfsfunktionen ────────────────────────────────────────────────────────────

def _post(path: str, data: dict) -> dict:
    r = requests.post(f"{BASE_URL}{path}", headers=HEADERS, json=data)
    r.raise_for_status()
    return r.json()


def _patch(path: str, data: dict) -> dict:
    r = requests.patch(f"{BASE_URL}{path}", headers=HEADERS, json=data)
    r.raise_for_status()
    return r.json()


def _query(db_id: str, filter_obj: Optional[dict] = None, sorts: Optional[list] = None) -> list:
    body: dict = {}
    if filter_obj:
        body["filter"] = filter_obj
    if sorts:
        body["sorts"] = sorts
    r = requests.post(f"{BASE_URL}/databases/{db_id}/query", headers=HEADERS, json=body)
    r.raise_for_status()
    return r.json().get("results", [])


def _title(page: dict) -> str:
    props = page.get("properties", {})
    for key in props:
        if props[key]["type"] == "title":
            parts = props[key]["title"]
            return "".join(p["plain_text"] for p in parts) if parts else "(kein Titel)"
    return "(kein Titel)"


def _select_value(page: dict, prop: str) -> str:
    sel = page.get("properties", {}).get(prop, {}).get("select")
    return sel["name"] if sel else ""


def _date_value(page: dict, prop: str) -> str:
    d = page.get("properties", {}).get(prop, {}).get("date")
    return d["start"] if d else ""


def _checkbox_value(page: dict, prop: str) -> bool:
    return page.get("properties", {}).get(prop, {}).get("checkbox", False)


def _page_url(page: dict) -> str:
    return page.get("url", "")


# ── Tasks ──────────────────────────────────────────────────────────────────────

def create_task(
    titel: str,
    prioritaet: str = "Mittel",
    status: str = "Offen",
    faellig: Optional[str] = None,
    kategorie: Optional[str] = None,
    notiz: Optional[str] = None,
) -> dict:
    """Erstellt einen neuen Task in Notion."""
    props: dict = {
        "Task": {"title": [{"text": {"content": titel}}]},
        "Priorität": {"select": {"name": prioritaet}},
        "Status": {"select": {"name": status}},
    }
    if faellig:
        props["Fällig am"] = {"date": {"start": faellig}}
    if kategorie:
        props["Kategorie"] = {"multi_select": [{"name": k.strip()} for k in kategorie.split(",")]}
    if notiz:
        props["Notizen"] = {"rich_text": [{"text": {"content": notiz}}]}

    page = _post("/pages", {"parent": {"database_id": TASKS_DB_ID}, "properties": props})
    return page


def list_tasks(status_filter: Optional[str] = None, nur_heute: bool = False) -> list:
    """Gibt Tasks zurück, optional gefiltert nach Status oder dem heutigen Fälligkeitsdatum."""
    filters = []
    if status_filter:
        filters.append({"property": "Status", "select": {"equals": status_filter}})
    if nur_heute:
        today = date.today().isoformat()
        filters.append({"property": "Fällig am", "date": {"equals": today}})

    filter_obj = None
    if len(filters) == 1:
        filter_obj = filters[0]
    elif len(filters) > 1:
        filter_obj = {"and": filters}

    return _query(
        TASKS_DB_ID,
        filter_obj=filter_obj,
        sorts=[{"property": "Fällig am", "direction": "ascending"}],
    )


def complete_task(page_id: str) -> None:
    """Markiert einen Task als erledigt."""
    _patch(f"/pages/{page_id}", {"properties": {"Status": {"select": {"name": "Erledigt"}}}})


def update_task_status(page_id: str, neuer_status: str) -> None:
    _patch(f"/pages/{page_id}", {"properties": {"Status": {"select": {"name": neuer_status}}}})


# ── Erinnerungen ───────────────────────────────────────────────────────────────

def create_reminder(
    titel: str,
    datum: str,
    typ: str = "Termin",
    notiz: Optional[str] = None,
) -> dict:
    """Erstellt eine neue Erinnerung."""
    props: dict = {
        "Titel": {"title": [{"text": {"content": titel}}]},
        "Typ": {"select": {"name": typ}},
        "Datum": {"date": {"start": datum}},
        "Erledigt": {"checkbox": False},
    }
    if notiz:
        props["Notiz"] = {"rich_text": [{"text": {"content": notiz}}]}
    return _post("/pages", {"parent": {"database_id": REMINDERS_DB_ID}, "properties": props})


def list_reminders(nur_offen: bool = True, tage_voraus: int = 7) -> list:
    """Gibt Erinnerungen der nächsten N Tage zurück."""
    today = date.today().isoformat()
    bis = (date.today() + timedelta(days=tage_voraus)).isoformat()
    filters: list = [
        {"property": "Datum", "date": {"on_or_after": today}},
        {"property": "Datum", "date": {"on_or_before": bis}},
    ]
    if nur_offen:
        filters.append({"property": "Erledigt", "checkbox": {"equals": False}})

    return _query(
        REMINDERS_DB_ID,
        filter_obj={"and": filters},
        sorts=[{"property": "Datum", "direction": "ascending"}],
    )


def complete_reminder(page_id: str) -> None:
    _patch(f"/pages/{page_id}", {"properties": {"Erledigt": {"checkbox": True}}})


# ── Tägliches Briefing ─────────────────────────────────────────────────────────

def daily_briefing() -> None:
    """Gibt ein vollständiges Tagesbriefing in der Konsole aus."""
    today = date.today()
    print(f"\n{'='*55}")
    print(f"  🤖 Dein tägliches Briefing — {today.strftime('%A, %d. %B %Y')}")
    print(f"{'='*55}\n")

    # Heutige Tasks
    heute_tasks = list_tasks(nur_heute=True)
    offene_tasks = list_tasks(status_filter="Offen")
    in_arbeit = list_tasks(status_filter="In Arbeit")

    print(f"📋 TASKS")
    print(f"   Heute fällig   : {len(heute_tasks)}")
    print(f"   Offen          : {len(offene_tasks)}")
    print(f"   In Arbeit      : {len(in_arbeit)}")

    if heute_tasks:
        print(f"\n   ⚡ Heute zu erledigen:")
        for t in heute_tasks:
            pri = _select_value(t, "Priorität")
            icon = "🔴" if pri == "Hoch" else "🟡" if pri == "Mittel" else "🟢"
            print(f"     {icon} {_title(t)}")

    if in_arbeit:
        print(f"\n   🔄 In Arbeit:")
        for t in in_arbeit[:5]:
            print(f"     • {_title(t)}")

    # Kommende Erinnerungen
    reminders = list_reminders(tage_voraus=7)
    print(f"\n⏰ ERINNERUNGEN (nächste 7 Tage): {len(reminders)}")
    if reminders:
        for r in reminders:
            d = _date_value(r, "Datum")
            typ = _select_value(r, "Typ")
            print(f"   📅 [{d}] {_title(r)}  ({typ})")

    print(f"\n{'='*55}")
    print(f"  Notion: https://app.notion.com")
    print(f"{'='*55}\n")


# ── CLI ────────────────────────────────────────────────────────────────────────

def cmd_task_add(args) -> None:
    faellig = args.faellig or None
    page = create_task(
        titel=args.titel,
        prioritaet=args.prioritaet,
        status="Offen",
        faellig=faellig,
        kategorie=args.kategorie,
        notiz=args.notiz,
    )
    print(f"✅ Task erstellt: {args.titel}")
    print(f"   🔗 {page.get('url', '')}")


def cmd_task_list(args) -> None:
    status = args.status if hasattr(args, "status") and args.status else None
    tasks = list_tasks(status_filter=status)
    if not tasks:
        print("Keine Tasks gefunden.")
        return
    print(f"\n📋 Tasks ({len(tasks)} gesamt)\n")
    for t in tasks:
        pri = _select_value(t, "Priorität")
        st = _select_value(t, "Status")
        faellig = _date_value(t, "Fällig am")
        icon = "🔴" if pri == "Hoch" else "🟡" if pri == "Mittel" else "🟢"
        datum_str = f"  [{faellig}]" if faellig else ""
        print(f"  {icon} [{st}]{datum_str} {_title(t)}")
        print(f"      {_page_url(t)}")


def cmd_reminder_add(args) -> None:
    page = create_reminder(
        titel=args.titel,
        datum=args.datum,
        typ=args.typ,
        notiz=args.notiz,
    )
    print(f"⏰ Erinnerung gesetzt: {args.titel} am {args.datum}")
    print(f"   🔗 {page.get('url', '')}")


def cmd_reminder_list(args) -> None:
    tage = getattr(args, "tage", 7)
    reminders = list_reminders(tage_voraus=tage)
    if not reminders:
        print(f"Keine Erinnerungen in den nächsten {tage} Tagen.")
        return
    print(f"\n⏰ Erinnerungen (nächste {tage} Tage)\n")
    for r in reminders:
        d = _date_value(r, "Datum")
        typ = _select_value(r, "Typ")
        print(f"  📅 [{d}] ({typ}) {_title(r)}")
        print(f"      {_page_url(r)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="bot",
        description="🤖 Dein Notion-Assistent — Tasks, Erinnerungen, Briefing",
    )
    sub = parser.add_subparsers(dest="cmd")

    # briefing
    sub.add_parser("briefing", help="Tägliches Briefing anzeigen")

    # task add
    ta = sub.add_parser("task-add", help="Neuen Task erstellen")
    ta.add_argument("titel", help="Titel des Tasks")
    ta.add_argument("-p", "--prioritaet", default="Mittel", choices=["Hoch", "Mittel", "Niedrig"])
    ta.add_argument("-d", "--faellig", help="Fälligkeitsdatum (YYYY-MM-DD)")
    ta.add_argument("-k", "--kategorie", help="Kategorie(n), kommagetrennt")
    ta.add_argument("-n", "--notiz", help="Zusätzliche Notiz")

    # task list
    tl = sub.add_parser("task-list", help="Tasks anzeigen")
    tl.add_argument("-s", "--status", help="Filter: Offen | In Arbeit | Erledigt | Pausiert")

    # reminder add
    ra = sub.add_parser("reminder-add", help="Neue Erinnerung setzen")
    ra.add_argument("titel", help="Titel der Erinnerung")
    ra.add_argument("datum", help="Datum (YYYY-MM-DD)")
    ra.add_argument("-t", "--typ", default="Termin", choices=["Termin", "Deadline", "Wiederholung", "Notiz"])
    ra.add_argument("-n", "--notiz", help="Zusätzliche Notiz")

    # reminder list
    rl = sub.add_parser("reminder-list", help="Erinnerungen anzeigen")
    rl.add_argument("--tage", type=int, default=7, help="Vorschau in Tagen (Standard: 7)")

    args = parser.parse_args()

    if not NOTION_TOKEN:
        print("❌ NOTION_TOKEN fehlt. Bitte .env konfigurieren.")
        sys.exit(1)

    match args.cmd:
        case "briefing":
            daily_briefing()
        case "task-add":
            cmd_task_add(args)
        case "task-list":
            cmd_task_list(args)
        case "reminder-add":
            cmd_reminder_add(args)
        case "reminder-list":
            cmd_reminder_list(args)
        case _:
            parser.print_help()


if __name__ == "__main__":
    main()
