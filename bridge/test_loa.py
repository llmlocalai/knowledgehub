#!/usr/bin/env python3
"""test_loa.py - lines of accounting out of public papers: the rules, without the library.  python3 test_loa.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh_loa as A
N = [0, 0]
def ok(what, v, more=""): N[0] += bool(v); N[1] += 1; print(("ok   " if v else "FAIL ") + what, "" if v else str(more)[:400])
ok("the three examples that the Navy manual prints", (A.navy_fund("1506", 2008, 2010, "0525"), A.navy_fund("1804", 2008, 2008, "1B4B"), A.navy_fund("1319", 2008, 2009, "0602782N")) == ("310830525", "210811B4B", "4108262782"))
ok("advance procurement ends in C, no-year money says X", A.navy_fund("1611", 2026, 2030, "2001", advance=True) == "332652001C" and A.navy_fund("4557", 2026, None, "0120") == "8026X0120")
ok("reimbursable money: R stands before the line", A.navy_fund("1804", 2026, 2026, "1B4B", reimbursable=True) == "21261R1B4B")
ok("an account without a code in the manual gets none", A.navy_fund("2020", 2026, 2026, "111") == "" and A.navy_fund("1319", 2026, 2027, "bad") == "")
ok("one title in the act, the FAST Book and the exhibit", A.key("RESEARCH, DEVELOPMENT, TEST AND EVALUATION, DEFENSE-WIDE") == A.key("Research, Development, Test & Evaluation, DefenseWide") and A.key("Shipbuilding and Conversion, Navy") != A.key("Aircraft Procurement, Navy"))
T = """TITLE IV
SEC. 8100. (a) The amounts appropriated in title IV are hereby reduced by $300 as follows: ‘‘Research, Development, Test and Evaluation, Army’’, $100,000; ‘‘Research, Development, Test and Evaluation, Navy’’, $200,000.
TITLE IX
MILITARY PERSONNEL, ARMY
For an additional amount for ‘‘Military Personnel, Army’’, $2,748,033,000, to remain available until September 30, 2027: Provided.
SEC. 124. For an additional amount for the accounts and in the amounts specified, to remain available until September 30, 2030:
‘‘Military Construction, Army’’, $144,000,000; ‘‘Military Construction, Army Reserve’’, $15,000,000: Provided, That
"""
L = """MILITARY PERSONNEL, ARMY
For pay, allowances, $54,538,366,000.
OPERATION AND MAINTENANCE, ARMY
For expenses, and not to exceed $12,478,000 can be used for emergencies, to be expended on his certificate, $33,306,117,000.
SHIPBUILDING AND CONVERSION, NAVY
For expenses necessary, as follows:
Carrier Replacement Program, $1,000,000,000;
In all: $30,941,928,000, to remain available for obligation until September 30, 2030.
DIVISION B—OTHER
CONSTRUCTION
For dams, $5,000,000."""
A.ACTS[2050] = ("999publ1",); A.paper = lambda n: (L if n == "999publ1" else T, "PLAW")
r = [(x["title"], x["amount"], x["last"]) for x in A.law(2050)]
ok("the act: title, amount and last year; a limit is not the amount; other divisions stay out", r == [("MILITARY PERSONNEL, ARMY", 54538366000, 2050), ("OPERATION AND MAINTENANCE, ARMY", 33306117000, 2050), ("SHIPBUILDING AND CONVERSION, NAVY", 30941928000, 2030)], r)
A.ACTS[2051] = ("999publ2",); m = [(x["title"], x["amount"], x["last"]) for x in A.more(2051)]
ok("money on top: one sentence, and a list of accounts", m == [("Military Personnel, Army", 2748033000, 2027), ("Military Construction, Army", 144000000, 2030), ("Military Construction, Army Reserve", 15000000, 2030)], m)
c = dict(A.cuts(2051)); ok("cuts stop where the title ends", sorted(v for x in c.values() for _, v in x) == [100000, 200000], c)
h = ["Account", "FY 2019 (Base + OCO) Amount", "FY 2020 Base Enacted Amount", "FY 2020 Total Enacted (Base+Emerg+ OCO) Amount", "FY 2021 Base Amount", "FY 2021 Total (Base + OCO) Amount"]; q = r"(?: Amount\\*?)"
ok("the right column of each year", (A.pick(h, 2021, A.WANT[0][1], q), A.pick(h, 2020, A.WANT[1][1], q), A.pick(h, 2019, A.WANT[2][1], q), A.pick(h, 2020, A.BASE, q)) == (5, 3, 1, 2))
g = lambda a, t="": (lambda *H: a if H[0] == "Account" else t)
ok("the department out of the account code; base closure is Defense", (A.account(g("2031A")), A.account(g("2050", "A")), A.account(g("051602", "N")), A.account(g("Total"))) == (("021", "2031"), ("021", "2050"), ("097", "0516"), ("", "")))
import sqlite3, tempfile
A.OUT = Path(tempfile.mkdtemp()); c = sqlite3.connect(A.OUT / "apportion.sqlite")
c.executescript("""CREATE TABLE files(id, file, fy, approved, folder, approver, law); CREATE TABLE lines(file, tas, account, line, split, what, usd); CREATE TABLE notes(file, no, text);
INSERT INTO files VALUES(1,'FY2026/a.json',2026,'2026-01-05','','',''),(2,'FY2026/b.json',2026,'2026-03-05','','','');
INSERT INTO lines VALUES(1,'017-2026/2030-1611-000','SCN','6011','','Virginia-Class Submarine program: shortfall',5000000),(2,'017-2026/2030-1611-000','SCN','6011','','Virginia-Class Submarine program: shortfall',7000000),(2,'017-2026/2030-1611-000','SCN','6012','','CVN 790 other',1);
INSERT INTO notes VALUES(2,'A2','Funds are available. For CVN 79, OMB gets notice 5 days before.');"""); c.commit(); c.close()
x = A.about(["Virginia Class"], set()); ok("an apportionment by program: the newest approval, once", len(x) == 1 and len(x[0][2]) == 1 and x[0][2][0]["value"] == "$7.0 million", x)
x = A.about(["CVN 79"], set()); ok("a footnote names the program; CVN 790 is another one", len(x[0][2]) == 1 and "5 days" in x[0][2][0]["fact"], x)
print(f"{N[0]} of {N[1]} pass"); sys.exit(N[0] != N[1])
