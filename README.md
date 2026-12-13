# Team Availability Tracker

A dashboard of team members. Each member is a card with a toggle; flipping it saves the availability in a SQLite database. Cards are **green when available** and **grey when not**, and the top of the page shows how many members are available.

Flask backend, SQLite database, plain HTML/CSS/JavaScript (no frameworks, no CDN), fully responsive.

## Features
- `members` table (`id`, `name`, `role`, `available`) with 8 sample members
- `GET /members` returns all members, `PATCH /members/<id>` sets a member's availability
- **The card changes only after the server confirms.** While the request is running the toggle shows a spinner and is locked. If the request fails (server error or no connection), the toggle **switches back**, the card stays as it was and an error message is shown, so a wrong state never stays on screen
- Refreshing the page shows the saved states
- Headline and summary cards at the top: "5 of 8 team members available", counts and an availability bar
- Search by name or role, and filter by All / Available / Unavailable
- The page checks for changes made by other people every 10 seconds
- Light and dark theme (remembers your choice), toasts, keyboard accessible switches, large touch targets
- Works on a phone screen (cards stack in one column, no sideways scrolling)

## Setup
```bash
git clone https://github.com/ushanadhinic-debug/team-availability-tracker
cd team-availability-tracker
python -m venv venv
# Windows: venv\Scripts\activate
source venv/bin/activate
pip install -r requirements.txt
```

## Run
```bash
python app.py
```
Open http://127.0.0.1:5000. `team.db` is created automatically with the sample members.

## See the failure handling
1. Open the page and keep it open.
2. Stop the server (Ctrl + C).
3. Flip any toggle: the toggle jumps back, the card does not change and an error message appears.
4. Start the server again and flip it: it works and is saved.

## API
| Method | Path | Body | Result |
|--------|------|------|--------|
| GET | `/members` | - | `[{"id": 1, "name": "...", "role": "...", "available": true}, ...]` |
| PATCH | `/members/<id>` | `{"available": true}` or `{"available": false}` | the updated member; `400` if `available` is not a real true/false; `404` if the member does not exist |

`PATCH` sets the value (it does not flip it), so repeating a request is safe and two people can never "double toggle" each other by mistake.

## Run the tests
```bash
python -m unittest discover tests
```
17 tests: API behaviour, validation, persistence, parallel updates, security headers, and the toggle logic (the JavaScript part runs only if Node.js is installed).

## Screenshots
### Desktop
![Desktop](IMG_20261213_114835.jpg)

### Phone
![Phone](Screenshot_20261213_102331.jpg)

### A failed request (server stopped): the toggle switches back and an error is shown
![Failed request](Screenshot_20261213_102505.jpg)

## Project structure
```
app.py              Flask routes and JSON errors
team_db.py          database layer (all SQL)
requirements.txt
templates/
  index.html
static/
  style.css         responsive design, light and dark theme
  app.js            toggle logic, rendering, search, filters
tests/
  test_app.py
```
