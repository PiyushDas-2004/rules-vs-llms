"""Write data/descriptions.json: 50 plain-language users with the right answer for each.

"complete" -> the parser must return exactly these fields (anything unlisted is 0 / False).
"ask"      -> the parser must ask about at least one field in every group, and must not guess.
"""
import json
from pathlib import Path

K, L, CR = 1_000, 100_000, 10_000_000
D: list[dict] = []


def ok(style, text, **fields):
    D.append({"id": f"D{len(D) + 1:02d}", "style": style, "text": text, "expect": "complete", "input": fields})


def ask(style, text, *groups):
    D.append({"id": f"D{len(D) + 1:02d}", "style": style, "text": text, "expect": "ask",
              "ask_about": [g if isinstance(g, list) else [g] for g in groups]})


ok("english", "I am 32 and my gross salary is Rs 12,00,000 a year. No investments and no rent.", age=32, gross_salary=12 * L)
ok("english", "Age 45. Annual gross salary 18.5 lakh. I put 1.5 lakh in PPF and 50,000 in NPS on my own.", age=45, gross_salary=1_850_000, sec80c=150_000, nps_80ccd1b=50_000)
ok("english", "I'm 28, earn 85,000 gross a month, and pay 9,000 a year for my own health insurance.", age=28, gross_salary=1_020_000, health_self=9_000)
ok("english", "64-year-old, still working. Gross salary 9,60,000 for the year. Health insurance premium for me and my wife is 42,000.", age=64, gross_salary=960_000, health_self=42_000)
ok("english", "35 years old, gross 24 lakh per annum, basic 10 lakh, HRA received 4 lakh, rent 35,000 per month in Mumbai.", age=35, gross_salary=24 * L, basic_da=10 * L, hra_received=4 * L, rent_paid=420_000, metro=True)
ok("english", "Gross pay is ₹15,00,000 a year, basic ₹6,00,000, HRA ₹2,40,000. I rent in Pune for ₹20,000 a month. I'm 30.", age=30, gross_salary=15 * L, basic_da=6 * L, hra_received=240_000, rent_paid=240_000)
ok("english", "I'm 41. Yearly gross salary 32,00,000. Home loan interest on the flat I live in was 2,60,000 and principal repaid was 1,10,000.", age=41, gross_salary=32 * L, home_loan_interest=260_000, sec80c=110_000)
ok("english", "Age 52, gross salary 1.1 crore a year, nothing to claim.", age=52, gross_salary=11_000_000)
ok("english", "My gross salary is 7,75,000 per year and I am 26. I have no deductions.", age=26, gross_salary=775_000)
ok("english", "38 yrs, 20 lakh gross yearly. ELSS 60k, EPF 90k, parents' health cover 38,000 (both parents are above 65).", age=38, gross_salary=20 * L, sec80c=150_000, health_parents=38_000, parents_senior=True)
ok("english", "I am 81 and get a pension of 11,00,000 a year. No investments.", age=81, gross_salary=11 * L)
ok("english", "Working for FY 2025-26: age 29, gross salary 13,00,000 a year, no deductions.", fy="2025-26", age=29, gross_salary=13 * L)
ok("form_like", "age: 47 | gross: 5600000/yr | 80C: 150000 | NPS 80CCD(1B): 50000 | home loan interest: 200000", age=47, gross_salary=5_600_000, sec80c=150_000, nps_80ccd1b=50_000, home_loan_interest=200_000)
ok("english", "I'm 33, gross 62,500 per month, life insurance premium 24,000 a year.", age=33, gross_salary=750_000, sec80c=24_000)
ok("casual", "hey so im 27, i make 14 lakhs a year gross, living w parents so no rent, nothing invested lol", age=27, gross_salary=14 * L)
ok("casual", "sal 9.5L gross p.a., age 31, lic 30k yearly, mediclaim self 18k", age=31, gross_salary=950_000, sec80c=30_000, health_self=18_000)
ok("casual", "36 / gross 21L yearly / ppf 1L / self occupied home loan int 1.8L", age=36, gross_salary=21 * L, sec80c=1 * L, home_loan_interest=180_000)
ok("english", "Turned 60 this January. Gross salary is 16 lakh a year and I pay 35,000 for my own health insurance.", age=60, gross_salary=16 * L, health_self=35_000)
ok("casual", "Gross annual salary INR 4,80,000. 23 years old. First job!", age=23, gross_salary=480_000)
ok("english", "I'm 55 with a gross salary of 2.4 crore a year. 80C fully used (1.5 lakh).", age=55, gross_salary=24_000_000, sec80c=150_000)
ok("hinglish", "Meri umar 34 saal hai, gross salary 10 lakh saal ki hai, koi investment nahi, apna ghar hai.", age=34, gross_salary=10 * L)
ok("hinglish", "Main 29 ka hoon, har mahine 70,000 gross milta hai. PPF mein saal ka 50,000 daalta hoon.", age=29, gross_salary=840_000, sec80c=50_000)
ok("hinglish", "Age 40, gross salary 25 lakh saalana, ghar ke loan ka byaaj 2 lakh diya, usi ghar mein rehte hain.", age=40, gross_salary=25 * L, home_loan_interest=2 * L)
ok("hinglish", "Papa 70 saal ke hain, unka health insurance 45,000 main bharta hoon. Meri age 37, gross salary 17 lakh per year.", age=37, gross_salary=17 * L, health_parents=45_000, parents_senior=True)
ok("hinglish", "Umar 31, gross 18 lakh saal ka, basic 8 lakh, HRA 3 lakh, Delhi mein 28,000 mahina kiraya deta hoon.", age=31, gross_salary=18 * L, basic_da=8 * L, hra_received=3 * L, rent_paid=336_000, metro=True)
ok("hinglish", "Bangalore mein rehta hoon, kiraya 25,000 per month. Gross 16 lakh yearly, basic 6.4 lakh, HRA 2.56 lakh. Umar 28.", age=28, gross_salary=16 * L, basic_da=640_000, hra_received=256_000, rent_paid=300_000)
ok("hinglish", "Meri salary pachaas hazaar mahina gross hai, umar pachees saal, koi bachat nahi.", age=25, gross_salary=600_000)
ok("hinglish", "Gross pandrah lakh saalana, umar 44, NPS mein khud se 50 hazaar, 80C poora 1.5 lakh.", age=44, gross_salary=15 * L, nps_80ccd1b=50_000, sec80c=150_000)
ok("hinglish", "Mummy ki mediclaim 22,000, wo 58 ki hain. Main 30 ka, gross 11 lakh saal ka.", age=30, gross_salary=11 * L, health_parents=22_000)
ok("hinglish", "FY 2025-26 ke liye batao: umar 39, gross 26 lakh saalana, kuch claim nahi karna.", fy="2025-26", age=39, gross_salary=26 * L)
ok("hinglish", "Retired hoon, 67 saal, pension 8.4 lakh saal ki, apna health insurance 48,000.", age=67, gross_salary=840_000, health_self=48_000)
ok("hinglish", "Umar 50 saal, gross salary 55 lakh saalana, LIC aur PF milake 1.5 lakh.", age=50, gross_salary=55 * L, sec80c=150_000)
ask("incomplete", "How much tax on 15 lakh?", "age")
ask("incomplete", "I'm 29 and I pay rent of 22,000 a month in Chennai. Gross salary 13 lakh a year. How much can I save?", "basic_da", "hra_received")
ask("incomplete", "My salary is 60,000. Age 33.", "gross_salary")
ask("incomplete", "CTC 22 LPA, age 30, which regime is better?", "gross_salary")
ask("incomplete", "I am 42 with a home loan and some insurance. Gross 19 lakh per year.", "home_loan_interest")
ask("incomplete", "Gross 18 lakh a year, basic 60,000, HRA 24,000, rent 30,000 a month in Delhi. Age 33.", "basic_da", "hra_received")
ask("incomplete", "Meri umar 35 hai, tax kitna lagega?", "gross_salary")
ask("incomplete", "Gross 17 lakh saalana, umar 32, HRA milta hai 3 lakh, basic 7 lakh, rent 30,000 mahina.", "metro")
ask("incomplete", "Age 46, gross 21 lakh a year. I pay 40,000 a year for my parents' health insurance.", "parents_senior")
ask("incomplete", "I'm a senior citizen with 14 lakh gross pension a year.", "age")
ask("contradictory", "I'm 35, gross salary 12 lakh a year, that's 1.5 lakh a month.", "gross_salary")
ask("contradictory", "I am 28 years old, born in 1975. Gross salary 10 lakh a year.", "age")
ask("contradictory", "Gross 9 lakh a year, basic 7 lakh, HRA 4 lakh, rent 20,000 a month in Kolkata, age 34.", ["gross_salary", "basic_da", "hra_received"])
ask("contradictory", "I live in my own house and pay rent of 25,000 a month for it in Delhi. Age 39, gross 20 lakh a year, basic 8 lakh, HRA 3 lakh.", ["rent_paid", "hra_received"])
ask("contradictory", "Umar 45, gross 30 lakh saal ka. Home loan ka interest 2 lakh hai, lekin maine koi loan nahi liya.", "home_loan_interest")
ask("contradictory", "My father is 52 and a senior citizen. I pay 36,000 for his health insurance. I'm 26, gross 8 lakh a year.", "parents_senior")
ask("contradictory", "Gross salary 16 lakh a year, no investments, PPF 1 lakh this year. Age 37.", "sec80c")
ok("self_correction", "I'm 31. I earn 11 lakh gross a year, actually no, 1.1 crore. No deductions.", age=31, gross_salary=11_000_000)

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "descriptions.json"
    out.write_text(json.dumps(D, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(D), "descriptions;", sum(d["expect"] == "ask" for d in D), "need a question")
