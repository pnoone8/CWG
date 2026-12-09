from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import pandas as pd
import streamlit as st

# Google Sheet: Data tab (gid=0)
SPREADSHEET_ID = "1R8ab2-Hy2ogEkgMPjAMxWPN2DAIlzcMhFsCfYaWKIr4"
SHEET_GID = "0"
SHEET_CSV_URL = (
    f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}"
    f"/export?format=csv&gid={SHEET_GID}"
)

PLAYER_COLUMNS = ["Player 1", "Player 2", "Player 3"]
REQUIRED_COLUMNS = [
    "Episode Date", "Episode Number", "Episode Name",
    "Player 1", "Player 2", "Player 3", "Winner",
]


@st.cache_data(ttl=300, show_spinner="Loading results from Google Sheets...")
def load_data():
    """Read the live Google Sheet (cached for 5 minutes)."""
    try:
        with urlopen(SHEET_CSV_URL, timeout=20) as response:
            file_bytes = response.read()
        data = pd.read_csv(BytesIO(file_bytes))
    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError(
            "I couldn't download the Google Sheet. Check that the sheet is "
            "accessible to the app (for example, shared with link-view access).\n\n"
            f"Technical detail: {error}"
        ) from error

    missing = [c for c in REQUIRED_COLUMNS if c not in data.columns]
    if missing:
        raise RuntimeError(
            "The downloaded sheet doesn't contain the expected columns: "
            + ", ".join(missing)
            + ". Check that gid=0 points to the Data tab."
        )

    for column in PLAYER_COLUMNS + ["Winner"]:
        data[column] = data[column].apply(
            lambda v: v.strip() if isinstance(v, str) else v
        )

    data["Episode Date"] = pd.to_datetime(
        data["Episode Date"], errors="coerce", dayfirst=True
    )
    return data


def format_episode_number(value):
    if pd.isna(value):
        return ""
    try:
        return str(int(value))
    except (ValueError, TypeError):
        return str(value)


def format_date(value):
    return "date not recorded" if pd.isna(value) else value.strftime("%d/%m/%Y")


def longest_streak(meetings, player):
    """Longest run of consecutive meetings won by `player`.

    `meetings` must already be sorted oldest to newest.
    Returns (length, start_date, end_date); length is 0 if the player has no wins.
    If two runs tie for longest, the more recent one is returned.
    """
    best = (0, pd.NaT, pd.NaT)
    run_length = 0
    run_start = pd.NaT
    for winner, date in zip(meetings["Winner"], meetings["Episode Date"]):
        if winner == player:
            if run_length == 0:
                run_start = date
            run_length += 1
            if run_length >= best[0]:
                best = (run_length, run_start, date)
        else:
            run_length = 0
    return best


st.set_page_config(page_title="Head-to-head results", layout="centered")
st.title("Head-to-head results")
st.write("Choose two contestants to see who has won when they met.")

if st.button("Refresh from Google Sheets"):
    load_data.clear()

try:
    data = load_data()
except RuntimeError as error:
    st.error(str(error))
    st.stop()

names = set()
for column in PLAYER_COLUMNS:
    names.update(v for v in data[column].dropna() if str(v).strip())
contestants = sorted(names)

if len(contestants) < 2:
    st.warning("Not enough contestants found in the sheet.")
    st.stop()

col1, col2 = st.columns(2)
first = col1.selectbox("First contestant", contestants, index=0)
second = col2.selectbox("Second contestant", contestants, index=1)

st.caption(f"Loaded {len(data)} episodes and {len(contestants)} contestants.")

if first == second:
    st.warning("Please select two different contestants.")
    st.stop()

# Only episodes where both played AND one of them won are counted.
both_played = data[PLAYER_COLUMNS].apply(
    lambda row: first in row.values and second in row.values, axis=1
)
meetings = data[both_played & data["Winner"].isin([first, second])].copy()
meetings = meetings.sort_values(
    ["Episode Date", "Episode Number"], na_position="last"
)

wins_first = int((meetings["Winner"] == first).sum())
wins_second = int((meetings["Winner"] == second).sum())

m1, m2, m3 = st.columns(3)
m1.metric(first, f"{wins_first} wins")
m2.metric(second, f"{wins_second} wins")
m3.metric("Meetings", len(meetings))

if meetings.empty:
    st.info(f"{first} and {second} have no recorded meetings.")
    st.stop()

# Current streak: latest uninterrupted run of wins by the same contestant.
streak_winner = meetings["Winner"].iloc[-1]
streak_length = 0
for winner in meetings["Winner"].iloc[::-1]:
    if winner != streak_winner:
        break
    streak_length += 1

st.success(
    f"Current streak: {streak_winner} "
    f"({streak_length} consecutive meeting{'s' if streak_length != 1 else ''})"
)

for player in (first, second):
    length, start, end = longest_streak(meetings, player)
    if length == 0:
        st.write(f"Longest winning streak for {player} - no wins")
        continue
    start_text, end_text = format_date(start), format_date(end)
    date_range = start_text if start_text == end_text else f"{start_text}-{end_text}"
    episodes_word = "episode" if length == 1 else "episodes"
    st.write(
        f"Longest winning streak for {player} - "
        f"{length} {episodes_word} ({date_range})"
    )

rows = []
for _, row in meetings.iterrows():
    participants = [
        row[c] for c in PLAYER_COLUMNS
        if pd.notna(row[c]) and str(row[c]).strip()
    ]
    winner = row["Winner"]
    others = [name for name in participants if name != winner]

    date_text = (
        "Date not recorded"
        if pd.isna(row["Episode Date"])
        else row["Episode Date"].strftime("%d/%m/%Y")
    )
    episode_name = row["Episode Name"] if pd.notna(row["Episode Name"]) else ""

    rows.append({
        "Date": date_text,
        "Result": f"{winner} won v " + " and ".join(others),
        "Episode": f"{format_episode_number(row['Episode Number'])} — {episode_name}",
    })

st.dataframe(pd.DataFrame(rows), hide_index=True)
