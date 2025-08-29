import re
import sys
import csv
import requests
from bs4 import BeautifulSoup

DEPARTMENT_URLS = {
    "CSC": "https://catalog.depaul.edu/course-descriptions/csc/",
    "IS":  "https://catalog.depaul.edu/course-descriptions/is/",
    "DSC": "https://catalog.depaul.edu/course-descriptions/dsc/",
    "ECT": "https://catalog.depaul.edu/course-descriptions/ect/",
    "SE":  "https://catalog.depaul.edu/course-descriptions/se/",
    "IT":  "https://catalog.depaul.edu/course-descriptions/it/",
    "HCI": "https://catalog.depaul.edu/course-descriptions/hci/",
    "PM":  "https://catalog.depaul.edu/course-descriptions/pm/",
    "NET": "https://catalog.depaul.edu/course-descriptions/net/",
}

DEPARTMENT_MAPPINGS = {
    "CSC": "Computer Science",
    "IS":  "Information Systems",
    "DSC": "Data Science",
    "ECT": "E-Commerce Technology",
    "SE":  "Software Engineering",
    "IT":  "Information Technology",
    "HCI": "Human-Computer Interaction",
    "PM":  "Project Management",
    "NET": "Network Engineering",
}

TITLE_RE_TMPL = r"{dept}\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(\d+(?:-\d+(?:\.\d+)?)?)\s*quarter hours"
PREREQ_CODE_RE_TMPL = r"(?:{choices})\s+\d+"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "text/html",
}

def fetch_html(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.text

def quarter_to_semester(hours_text: str) -> float:
    if "-" in hours_text:
        h = max(float(x) for x in hours_text.split("-"))
    else:
        h = float(hours_text)
    return round(h / 1.5, 4)

def get_description(title_block):
    p = title_block.find_next(lambda tag: tag.name == "p" and "courseblockdesc" in tag.get("class", []))
    return p.get_text(strip=True) if p else None

def get_prerequisites(title_block):
    p = title_block.find_next(lambda tag: tag.name == "p" and "courseblockextra" in tag.get("class", []))
    if not p:
        return None
    text = p.get_text(" ", strip=True)
    if "prerequisite" not in text.lower():
        return None

    dept_choices = "|".join(map(re.escape, DEPARTMENT_URLS.keys()))
    code_re = re.compile(PREREQ_CODE_RE_TMPL.format(choices=dept_choices), flags=re.IGNORECASE)

    found = []
    for m in code_re.findall(text):
        mm = re.match(r"(\w+)\s+(\d+)", m, flags=re.IGNORECASE)
        if mm:
            found.append(f"{mm.group(1).upper()} {mm.group(2)}")

    if not found:
        return None

    prereq_type = "OR" if re.search(r"\bor\b", text, flags=re.IGNORECASE) else "AND"
    return prereq_type + ": " + ", ".join(found)

def scrape_department(dept_code: str) -> list[dict]:
    dept_code = dept_code.upper()
    if dept_code not in DEPARTMENT_URLS:
        raise ValueError(f"Unknown department code: {dept_code}")

    html = fetch_html(DEPARTMENT_URLS[dept_code])
    soup = BeautifulSoup(html, "html.parser")
    department = DEPARTMENT_MAPPINGS.get(dept_code, dept_code)

    title_blocks = soup.select(".courseblocktitle")
    pattern = re.compile(TITLE_RE_TMPL.format(dept=re.escape(dept_code)), flags=re.IGNORECASE)

    courses = []
    for tb in title_blocks:
        title_text = tb.get_text(" ", strip=True).replace("\u00A0", " ")
        m = pattern.search(title_text)
        if not m:
            continue

        courses.append({
            "Code": dept_code,
            "Department": department,
            "Course Number": m.group(1),
            "Name": m.group(2).strip(),
            "Credit Hours (semester)": quarter_to_semester(m.group(3)),
            "Description": get_description(tb),
            "Prerequisites": get_prerequisites(tb) or "",
        })

    return courses

def main():
    dept = (sys.argv[1] if len(sys.argv) > 1 else "CSC").upper()
    outfile = f"{dept}_courses.csv"

    courses = scrape_department(dept)
    if not courses:
        print(f"No courses found for {dept}")
        return

    with open(outfile, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=courses[0].keys())
        writer.writeheader()
        writer.writerows(courses)

    print(f"Saved {len(courses)} courses to {outfile}")

if __name__ == "__main__":
    main()
