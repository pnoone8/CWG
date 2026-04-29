import pandas as pd

url = "https://docs.google.com/spreadsheets/d/1R8ab2-Hy2ogEkgMPjAMxWPN2DAIlzcMhFsCfYaWKIr4/export?format=csv&gid=0"

df = pd.read_csv(url)

players = ["Player 1", "Player 2", "Player 3"]

h2h = {}

for _, row in df.iterrows():
    contestants = []

    for col in players:
        player = row[col]
        if pd.notna(player):
            contestants.append(player)

    winner = row["Winner"]

    for i in range(len(contestants)):
        for j in range(i + 1, len(contestants)):
            p1 = contestants[i]
            p2 = contestants[j]

            matchup = tuple(sorted([p1, p2]))

            if matchup not in h2h:
                h2h[matchup] = {matchup[0]: 0, matchup[1]: 0}

            if winner in h2h[matchup]:
                h2h[matchup][winner] += 1

for matchup, record in h2h.items():
    print(matchup)
    print(record)
    print()