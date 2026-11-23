# 6–7 minute presentation outline

1. **Problem and design (1 min):** Explain the Person → LibraryMember
   hierarchy, LibraryItem, Loan, and the three in-memory services.
2. **CSV relationships (1 min):** Show IDs in `loans.csv` linking members and
   items, and explain startup validation.
3. **Live persistence (1.5 min):** Register, borrow, and return an item; open
   the changed CSV rows; restart and show the records remain.
4. **Integrity and error handling (1 min):** Explain duplicate IDs, missing
   references, active-loan availability, nonsequential loan ID allocation, and
   the missing/malformed CSV messages.
5. **Analytics (1 min):** Show pandas grouped counts and the matplotlib PNG.
6. **Quality evidence (1 min):** Run or show the automated tests and explain
   the individual GenAI appendix logs.
