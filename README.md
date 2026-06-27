# 🤖 Notion Assistent Bot

Deine rechte Hand — erstellt Tasks, setzt Erinnerungen und gibt dir jeden Morgen ein Briefing.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# .env mit deinem Notion Token befüllen
```

### Notion Integration einrichten

1. Gehe zu https://www.notion.so/my-integrations
2. Klicke „New integration" → Name z.B. „Mein Assistent Bot"
3. Kopiere den **Internal Integration Secret** → `NOTION_TOKEN` in `.env`
4. Öffne deine Notion-Seite **„🤖 Mein Assistent"**
5. Klicke oben rechts `...` → „Connections" → deine Integration hinzufügen

Die DB-IDs in `.env.example` sind bereits vorkonfiguriert — sie stammen aus den erstellten Datenbanken.

## Befehle

### Tägliches Briefing
```bash
python bot.py briefing
```

### Tasks verwalten
```bash
# Neuer Task
python bot.py task-add "Präsentation fertigstellen" -p Hoch -d 2026-07-01 -k Arbeit

# Tasks anzeigen
python bot.py task-list
python bot.py task-list --status "In Arbeit"
```

### Erinnerungen
```bash
# Neue Erinnerung
python bot.py reminder-add "Meeting mit Team" 2026-06-30 -t Termin

# Erinnerungen der nächsten 7 Tage
python bot.py reminder-list
python bot.py reminder-list --tage 14
```

## Automatisch jeden Morgen (optional)

Cron-Job einrichten (täglich 08:00 Uhr):
```
0 8 * * * cd /pfad/zum/bot && python bot.py briefing
```

## Notion Datenbanken

| Datenbank | Zweck |
|-----------|-------|
| Tasks & To-Dos | Alle Aufgaben mit Status, Priorität, Fälligkeitsdatum |
| Erinnerungen | Termine, Deadlines, Wiederholungen |

Beide Datenbanken findest du unter der Seite **„🤖 Mein Assistent"** in Notion.
