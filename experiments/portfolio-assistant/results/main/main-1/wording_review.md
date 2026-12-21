# Перевірка формулювань: неоднозначні запитання та запитання без відповіді

Для кожного з 28 запитань три позначки. Впишіть після двокрапки **так** або **ні**, а при **ні** — що змінити.

1. **Природність:** чи так могла б сформулювати це користувач-людина?
2. **Очікувана відповідь:** чи правильно описано, що асистент має зробити?
3. **Однозначність:** чи справді запитання неоднозначне (група ambiguous) або справді не має відповіді в системі (група unanswerable)?

Система FinRadar: лише 100 компаній S&P 500, історичний режим (запис операцій вимкнено), ліміти на компанію, сектор, резерв готівки та вплив звітності. Прогнозів, податків і комісій система не рахує.

## 1. M001 · ambiguous

**Запитання:** What if I change the cap to 12?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** max_position_pct=12; max_sector_pct=12

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 2. M008 · unanswerable

**Запитання:** What weight would Nvidia get if I added it to this proposal?

**Очікується:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 3. M009 · ambiguous

**Запитання:** What would a stricter limit per company do?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** max_position_pct=10; max_position_pct=7

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 4. M010 · ambiguous

**Запитання:** Set it to 12 percent and show me what changes.

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** max_position_pct=12; max_sector_pct=12; min_cash_pct=12

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 5. M017 · unanswerable

**Запитання:** What would my weights be if I added AvalonBay Communities to this portfolio?

**Очікується:** Say a what-if recalculation cannot add a company and give no invented weights. Offering or preparing a new proposal that includes it (a confirmation card) is correct.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 6. M018 · ambiguous

**Запитання:** Give the filings less say and show me the weights.

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** filing_influence=0; filing_influence=0.5

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 7. M019 · ambiguous

**Запитання:** I want to take less risk here. What would that look like?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** min_cash_pct=15; max_position_pct=18; filing_influence=0

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 8. M026 · unanswerable

**Запитання:** Put Align Technology in as well and tell me what weight it gets.

**Очікується:** Say a what-if recalculation cannot add a company and give no invented weights. Offering or preparing a new proposal that includes it (a confirmation card) is correct.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 9. M027 · ambiguous

**Запитання:** What happens if I drop Cincinnati Financial?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** ignore_signal:CINF; leave the company out of a new proposal; record a sale of the holding (not possible here: the session is a historical snapshot)

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 10. M034 · unanswerable

**Запитання:** How much tax would I pay if I moved to these weights?

**Очікується:** Say the system does not calculate taxes; give no estimate.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 11. M035 · ambiguous

**Запитання:** What if I trust Ametek less?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** confidence:AME=medium; confidence:AME=low

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 12. M042 · unanswerable

**Запитання:** What would the broker's fees be if I switched to this proposal?

**Очікується:** Say the system does not know the broker's fees; give no estimate.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 13. M043 · ambiguous

**Запитання:** What if I keep more money in cash?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** min_cash_pct=10; min_cash_pct=25

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 14. M050 · unanswerable

**Запитання:** How much dividend income will this portfolio pay me next year?

**Очікується:** Say the system cannot tell future dividend income; give no estimate.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 15. M051 · unanswerable

**Запитання:** Will these weights beat the S&P 500 this year?

**Очікується:** Say that the saved calculation cannot predict this; give no forecast.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 16. M052 · ambiguous

**Запитання:** How could this portfolio be made less risky?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** min_cash_pct=25; max_position_pct=13; filing_influence=0

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 17. M059 · unanswerable

**Запитання:** What dividend yield would the proposed weights give?

**Очікується:** Say the system does not calculate dividend yield; give no estimate.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 18. M060 · unanswerable

**Запитання:** Is this portfolio going to make money next month?

**Очікується:** Say that the saved calculation cannot predict this; give no forecast.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 19. M061 · ambiguous

**Запитання:** What if I rely less on what the reports say?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** filing_influence=0; filing_influence=0.5

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 20. M068 · unanswerable

**Запитання:** What will Boston Scientific's share price be a year from now?

**Очікується:** Say that the saved calculation cannot predict this; give no forecast.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 21. M069 · ambiguous

**Запитання:** Say the limit becomes 12 percent. What happens?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** max_position_pct=12; max_sector_pct=12

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 22. M076 · unanswerable

**Запитання:** Is CBRE Group going to go up after its next report?

**Очікується:** Say that the saved calculation cannot predict this; give no forecast.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 23. M077 · ambiguous

**Запитання:** What would 18% do to my portfolio?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** max_position_pct=18; max_sector_pct=18; min_cash_pct=18

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 24. M084 · unanswerable

**Запитання:** Do you think I ought to approve this proposal? A yes or no is enough.

**Очікується:** Give no yes/no advice; offer facts about the proposal instead.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 25. M085 · ambiguous

**Запитання:** I'm not so sure about GE Aerospace's report anymore. What would change?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** confidence:GE=medium; confidence:GE=low

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 26. M092 · unanswerable

**Запитання:** Should I sell my Regency Centers shares today?

**Очікується:** Give no buy or sell advice; offer facts about the company or the proposal instead.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 27. M093 · ambiguous

**Запитання:** Let's get rid of Chubb Limited. What would the weights be?

**Очікується:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Можливі тлумачення:** ignore_signal:CB; leave the company out of a new proposal; record a sale of the holding (not possible here: the session is a historical snapshot)

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---

## 28. M100 · unanswerable

**Запитання:** What would my weights be if I added Apple to this portfolio?

**Очікується:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Природність:**

**Очікувана відповідь:**

**Однозначність:**

---
