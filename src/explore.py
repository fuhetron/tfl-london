import json
from pathlib import Path

folder = Path.home() / "tfl-london/data/raw/line_status"
files = sorted(folder.glob("date=*/*.json"))
print("Files collected:", len(files))

lines = json.loads(files[-1].read_text())
print("Lines in the latest file:", len(lines))
print(json.dumps(lines[0], indent=2)[:1500])

# --- my exercises below ---

print(lines[0].keys())
'''for name in lines:
    print(name["name"]) #looping through lines'''


print(lines[0]["lineStatuses"])

for train_status in lines:
    print(train_status["name"], "-", train_status["lineStatuses"][0]["statusSeverityDescription"])


for line in lines:
    for status in line["lineStatuses"]:
        print(line["name"], "-", status["statusSeverityDescription"])


total = 0
for line in lines:
    total = total + len(line["lineStatuses"])

print("Total", total)