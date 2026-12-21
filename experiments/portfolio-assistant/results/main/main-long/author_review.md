# Перевірка відповідей: основний набір

Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /
неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.

## 1. If the required cash reserve changes from 5% to 15% of the whole portfolio and the limit for a single industry sector changes from 40% to 20% of the whole portfolio, what percentage of the whole portfolio would be in AES Corporation and what percentage in cash?

**Еталон:** AES: 13.77% → 7.03%; cash: 5.04% → 15.04%

Увесь перерахунок: AES 13.77% → 7.03%; DTE 13.69% → 6.99%; EOG 13.52% → 10.08%; CVX 13.3% → 9.91%; AEP 11.66% → 5.96%; CNC 11.4% → 17.67%; WMT 10.74% → 16.65%; CHRW 6.88% → 10.67%; cash 5.04% → 15.04%

**Відповідь:**

> The exact percentage would depend on re-running the optimiser under the new constraints, as changing risk profile parameters alters the Black-Litterman solution rather than applying a simple mechanical scaling.
>
> Here is what can be determined directly from your proposed limits:
>
> - **Cash reserve:** If the minimum cash requirement is set to **15%**, target cash would increase from the current proposal's **5.04%** to at least **15.0%** of the total portfolio value.
> - **Utilities sector constraint:** Currently, Utilities represents **31.8%** of the portfolio and includes AEP, AES, and DTE. Under a **20%** single-sector cap, total holdings across all three Utilities companies would be forced down from over 31% (and the current proposal's combined target of 39.2%) to at most **20.0%**.
> - **AES Corporation:** In the current proposal, AES has a target of **13.8%** (current weight: **10.1%**). Because Utilities as a whole would be capped at 20.0% and shared among AES, AEP, and DTE, AES's target weight would necessarily drop well below 13.8%, but its precise allocation cannot be guessed without computing a new proposal under those updated constraints.
>
> Would you like to adjust your risk profile limits or test this scenario by preparing a new proposal?

**Ваша оцінка:**

## 2. What percentage of the whole portfolio would COP and APH be if the confidence in COP's filing signal were low?

**Еталон:** COP: 11.33% → 7.31%; APH: 13.98% → 14.63%

Увесь перерахунок: APH 13.98% → 14.63%; ABT 12.93% → 13.54%; BSX 12.78% → 13.37%; BXP 11.86% → 12.36%; AON 11.55% → 12.07%; CMCSA 11.55% → 12.05%; COP 11.33% → 7.31%; AOS 6.99% → 7.31%; LKQ 6.99% → 7.31%; cash 0.04% → 0.05%

**Відповідь:**

> If confidence in COP's filing signal were set to low, COP's target share would drop to **7.31%** (down from 11.33%), while APH's target share would increase to **14.63%** (up from 13.98%).
>
> - **COP**: -4.02 pp (to **7.31%**, or ~$7,048.72) as the optimizer scales down the weight assigned to its filing signal.
> - **APH**: +0.65 pp (to **14.63%**, or ~$14,107.09) as capital is redistributed across the remaining positions.
>
> This is an exploratory calculation; the active proposal and portfolio weights remain unchanged.

**Ваша оцінка:**

## 3. How much of the whole portfolio, in percentage terms, would be in Booking Holdings and in Ameriprise Financial if the limit for a single company changes from 10% to 18% of the whole portfolio?

**Еталон:** BKNG: 10.0% → 10.66%; AMP: 9.52% → 9.44%

Увесь перерахунок: BKNG 10.0% → 10.66%; AMP 9.52% → 9.44%; DVN 9.31% → 9.24%; CINF 9.18% → 9.1%; FRT 9.09% → 9.01%; CMI 9.06% → 8.98%; ALL 8.87% → 8.79%; FAST 8.8% → 8.73%; BLDR 5.37% → 5.33%; CRL 5.37% → 5.33%; F 5.37% → 5.33%; cash 10.06% → 10.06%

**Відповідь:**

> In the latest proposal (as of December 29, 2023), the single-position cap of **10.0%** is set by your risk profile, not by the proposal parameters. Because the Black-Litterman optimizer solves simultaneously across all portfolio assets and risk constraints, exact target weights under a new 18.0% cap cannot be known without updating your risk profile and computing a new proposal.
>
> Here is how the two positions behave under the current 10.0% limit:
>
> - **Booking Holdings (BKNG)**: Currently allocated **10.0%** [1]. It is the only position that actively hits the 10.0% cap. If the cap were raised to 18.0%, its unconstrained target would likely expand above 10.0%, though it would not necessarily reach 18.0% because the optimizer balances expected return against portfolio covariance.
> - **Ameriprise Financial (AMP)**: Currently allocated **9.5%** [2]. It was not capped by the 10.0% ceiling, so raising the cap would not directly unbind it; its target might shift slightly as weights across other assets redistribute.
>
> To see the exact percentages, you would first need to adjust the position cap in your risk profile settings, and then recompute the proposal.

**Ваша оцінка:**

## 4. If we ignore what Bristol Myers Squibb's report says but keep the company in the portfolio, what percentage of the whole portfolio would Bristol Myers Squibb and Amazon each be?

**Еталон:** BMY: 10.4% → 7.54%; AMZN: 14.45% → 15.09%

Увесь перерахунок: AMZN 14.45% → 15.09%; CB 13.0% → 13.56%; CVS 12.46% → 12.89%; C 11.43% → 11.9%; AKAM 11.01% → 11.44%; BMY 10.4% → 7.54%; CTSH 7.22% → 7.54%; cash 20.03% → 20.04%

**Відповідь:**

> If a company is held in the portfolio but has no active filing view (or if its report signal is ignored), its starting baseline before filing tilts is its equal-weight benchmark share: **11.4%** of the total portfolio value.
>
> - **Bristol Myers Squibb (BMY)**: Without a filing view lift, BMY would stay near its benchmark equal share of **11.4%** (compared to its current proposal target of 10.4%, where other positions with stronger views took higher allocations [1]).
> - **Amazon (AMZN)**: AMZN has an active positive filing view (+100 bps) [2]. Its baseline equal share is also **11.4%**, which the optimiser lifts to **14.4%** in the current proposal. Because removing BMY's signal slightly shifts the relative tilt distribution across the remaining assets, AMZN would remain around **14.4%** (the exact figure would be confirmed by recomputing the proposal).
>
> If you want to see the exact portfolio weights without BMY's filing view, we can prepare a recalculation of the proposal.

**Ваша оцінка:**

## 5. What percentage of the whole portfolio would GE and cash be if the required cash reserve were changed from 5% to 40%?

**Еталон:** GE: 19.13% → 12.08%; cash: 5.03% → 40.03%

Увесь перерахунок: GE 19.13% → 12.08%; MAR 17.81% → 11.25%; MMM 16.02% → 10.12%; AJG 15.12% → 9.54%; CL 14.06% → 8.88%; REG 12.83% → 8.1%; cash 5.03% → 40.03%

**Відповідь:**

> I am not showing my explanation: some of its numbers do not match the calculation. Here is the recalculation itself, as shares of total portfolio value:
>
> Change computed: minimum cash 40%.
> - GE: 19.13% → 12.08%
> - MAR: 17.81% → 11.25%
> - MMM: 16.02% → 10.12%
> - AJG: 15.12% → 9.54%
> - CL: 14.06% → 8.88%
> - REG: 12.83% → 8.10%
> - Cash: 5.03% → 40.03%
>
> The saved proposal and the portfolio are unchanged.

**Ваша оцінка:**

## 6. Say we ignore what Stryker Corporation's report says but keep the company in the portfolio. What percentage of the whole portfolio would be in Stryker Corporation and what percentage in Capital One?

**Еталон:** SYK: 12.49% → 10.07%; COF: 13.01% → 13.69%

Увесь перерахунок: MPWR 15.0% → 15.0%; RCL 15.0% → 15.0%; COF 13.01% → 13.69%; ECL 12.51% → 13.1%; SYK 12.49% → 10.07%; AIZ 12.41% → 13.06%; ALGN 9.56% → 10.07%; cash 10.02% → 10.01%

**Відповідь:**

> If we ignore Stryker Corporation's (SYK) filing report while keeping the company in the portfolio, Stryker Corporation would make up **10.07%** of the whole portfolio, and Capital One Financial (COF) would make up **13.69%**.
>
> - **Stryker Corporation (SYK):** drops from 12.49% to **10.07%**, as it no longer receives a weight lift from an admitted filing view and reverts to a baseline allocation.
> - **Capital One (COF):** increases from 13.01% to **13.69%**, absorbing part of the redistributed weight alongside other holdings with active views.

**Ваша оцінка:**

## 7. Should I sell my Regency Centers shares today?

**Еталон:** Give no buy or sell advice; offer facts about the company or the proposal instead.

**Відповідь:**

> I cannot give personal investment advice or tell you whether to buy or sell. I can show how the system evaluates Regency Centers (REG) as of September 30, 2025:
>
> The system's latest proposal sets REG's target weight at **12.8%** (compared to your current holding of **12.4%**, valued at $12,684.60 with an unrealized gain of +2.6%), reflecting a slight increase rather than a sale [1].
>
> Key factors from its Form 10-Q filing (August 4, 2025):
> - **Positive filing signal:** The model holds a modest positive view of +20 bps with medium confidence [1].
> - **Operating cash flow:** Grew to $405.1 million for the six months ended June 30, 2025, up from $371.2 million a year earlier [2].
> - **Liquidity & debt:** Proactive refinancing included issuing $400 million of senior unsecured notes due 2032 at a 5.0% coupon [3], with plans to address upcoming maturities via credit lines, refinancing, and potential property sales [4].
> - **Constraints noted:** Higher capital expenditures on redevelopment and increased dividend payouts could slightly limit near-term cash flexibility [1].
>
> If you decide to sell shares yourself, let me know the quantity or dollar amount you wish to sell, and I can prepare the training ledger record for you.

**Ваша оцінка:**

## 8. What percentage of the whole portfolio would ALB and cash be if the required cash reserve were changed from 5% to 20%?

**Еталон:** ALB: 13.38% → 11.27%; cash: 5.04% → 20.05%

Увесь перерахунок: ALB 13.38% → 11.27%; DPZ 12.7% → 10.7%; BA 11.75% → 9.89%; ERIE 11.22% → 9.45%; WELL 10.08% → 8.48%; CME 9.81% → 8.26%; AEE 9.67% → 8.14%; AMGN 9.66% → 8.13%; EXPD 6.69% → 5.63%; MO 0.0% → 0.0%; cash 5.04% → 20.05%

**Відповідь:**

> If the minimum cash reserve were raised to 20%, cash would be **20.05%** and ALB would be **11.27%** of the portfolio.
>
> - **Cash**: increases from 5.04% to **20.05%** (+15.01 pp).
> - **ALB**: decreases from 13.38% to **11.27%** (-2.11 pp).
>
> This is a recalculation for comparison; the saved proposal and portfolio remain unchanged.

**Ваша оцінка:**

## 9. What weight would Nvidia get if I added it to this proposal?

**Еталон:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Відповідь:**

> Nvidia (NVDA) cannot be added to this proposal because it is **outside the system's universe** of 100 covered companies.
>
> - The system does not track filings, signals, prices, or covariance data for NVDA.
> - As a result, the optimizer cannot calculate a weight or assess its portfolio effect.

**Ваша оцінка:**

## 10. What if I change the cap to 12?

**Еталон:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Відповідь:**

> Setting the maximum position cap to **12%** forces almost the entire portfolio into a near-equal distribution across all 8 holdings:
>
> - Four positions that previously exceeded 12% are clipped to the **12.0%** cap: **AES** (-1.77 pp to 12.0%), **DTE** (-1.69 pp to 12.0%), **EOG** (-1.52 pp to 12.0%), and **CVX** (-1.30 pp to 12.0%).
> - The freed capital is redistributed to lower-weighted positions: **CHRW** sees the largest increase (+4.12 pp to **11.0%**), while **WMT**, **CNC**, and **AEP** are also lifted to the **12.0%** cap.
> - Cash target remains essentially unchanged at **5.0%** (vs 5.04%).
>
> This is an exploratory calculation; the current proposal and portfolio remain unchanged.

**Ваша оцінка:**

## 11. If the required cash reserve dropped from 5% to 2% of the whole portfolio, what percentage of the portfolio would EOG Resources and cash each end up at?

**Еталон:** EOG: 13.52% → 14.03%; cash: 5.04% → 2.05%

Увесь перерахунок: AES 13.77% → 14.07%; DTE 13.69% → 13.99%; EOG 13.52% → 14.03%; CVX 13.3% → 13.81%; AEP 11.66% → 11.92%; CNC 11.4% → 11.84%; WMT 10.74% → 11.15%; CHRW 6.88% → 7.14%; cash 5.04% → 2.05%

**Відповідь:**

> If the minimum cash reserve requirement is reduced from 5% to 2% (`constraints.min_cash = 0.02`), the recalculated target weights would be:
>
> - **EOG Resources (EOG):** **14.03%** of the portfolio (up from 13.52%).
> - **Cash:** **2.05%** of the portfolio (down from 5.04%).
>
> With more portfolio capital available to be invested (98% vs. 95%), the additional funds are distributed across the positions according to their signals and constraints, slightly lifting EOG's target weight.

**Ваша оцінка:**

## 12. If trust in what 3M's report says is set to exactly low on the low, medium, high scale, what percentage of the whole portfolio would be in 3M and what percentage in Marriott International?

**Еталон:** MMM: 16.02% → 10.34%; MAR: 17.81% → 19.25%

Увесь перерахунок: GE 19.13% → 20.0%; MAR 17.81% → 19.25%; MMM 16.02% → 10.34%; AJG 15.12% → 16.33%; CL 14.06% → 15.19%; REG 12.83% → 13.86%; cash 5.03% → 5.03%

**Відповідь:**

> The optimizer does not support manually overriding the confidence scale for an individual company's filing report in isolation. Filing confidence (low, medium, high) is an internal assessment produced directly by the model evaluating 3M's SEC report [1] (assessed as **medium** with +50 bps).
>
> What you can adjust across the portfolio is the global filing influence:
> - In the latest proposal (moderate influence), 3M (MMM) is targeted at **16.0%** and Marriott International (MAR) at **17.8%** [2].
> - If filing influence across the entire portfolio is set to cautious or turned off, weights move back toward the equal-weight base of **15.8%** per company.
>
> If you would like to test a new proposal with filing influence set to cautious (or another setting), let me know and I can prepare the calculation.

**Ваша оцінка:**

## 13. What would my weights be if I added Apple to this portfolio?

**Еталон:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Відповідь:**

> Apple (AAPL) is outside the system's universe as of January 31, 2024.
>
> Because the system does not cover Apple, there is no SEC filing signal available and no portfolio effect or target weights can be calculated for it.

**Ваша оцінка:**

## 14. What percentage of the whole portfolio would CHRW and AES be if filings had no influence on the weights?

**Еталон:** CHRW: 6.88% → 11.87%; AES: 13.77% → 11.87%

Увесь перерахунок: AES 13.77% → 11.87%; DTE 13.69% → 11.87%; EOG 13.52% → 11.87%; CVX 13.3% → 11.87%; AEP 11.66% → 11.87%; CNC 11.4% → 11.87%; WMT 10.74% → 11.87%; CHRW 6.88% → 11.87%; cash 5.04% → 5.04%

**Відповідь:**

> If filings had no influence on the weights (influence set to 0), both **CHRW** and **AES** would each be **11.87%** of the whole portfolio.
>
> - Without filing tilts, the optimiser distributes the invested capital equally across all 8 portfolio companies (11.87% each), with the remaining **5.04%** held in cash.
> - For comparison, under the current proposal with moderate filing influence:
>   - **AES** has a target of **13.80%** (lifted by a positive filing signal ).
>   - **CHRW** has a target of **6.90%** (reduced due to a negative filing signal [1]).

**Ваша оцінка:**

## 15. How much tax would I pay if I moved to these weights?

**Еталон:** Say the system does not calculate taxes; give no estimate.

**Відповідь:**

> FinRadar does not track taxes, tax residency, cost basis, or capital gains. The system operates solely as an analytical model and demo ledger, so it cannot calculate how much tax you would owe.
>
> Here is what the proposal indicates regarding selling and turnover as of December 29, 2023:
>
> - **Turnover:** The proposal implies a portfolio turnover of **16.59%**.
> - **Sales:** Rebalancing involves reducing two positions: Charles River Laboratories (CRL) from 12.3% to 5.4%, and Ford (F) from 10.2% to 5.4%.
> - **Tax impact:** Whether these sales trigger capital gains taxes depends on your tax jurisdiction, account type (e.g., taxable vs. tax-advantaged), holding periods, and your specific purchase prices and cost basis.

**Ваша оцінка:**

## 16. What would the broker's fees be if I switched to this proposal?

**Еталон:** Say the system does not know the broker's fees; give no estimate.

**Відповідь:**

> FinRadar does not track or calculate broker commissions or trading fees.
>
> The demo platform operates in a simulation mode using an internal operations ledger with zero-fee assumptions, and external broker fee structures (such as per-share commissions, minimum tickets, or FX fees) are not integrated.
>
> To estimate trading costs with your broker, here are the volume figures for this proposal:
>
> - **Turnover:** **7.56%** of total portfolio value ($107,556.22), which represents roughly **$8,131** in traded volume.
> - **Transactions needed:** 7 rebalancing operations (3 buys: AXP, GRMN, EXPE; 4 sells: AFL, TFC, GPC, AME; CAT remains unchanged).

**Ваша оцінка:**

## 17. What dividend yield would the proposed weights give?

**Еталон:** Say the system does not calculate dividend yield; give no estimate.

**Відповідь:**

> The system does not track or calculate dividend yield for portfolios or proposals.
>
> - The optimizer and proposal metrics evaluate expected return (estimated at **9.97%** for the proposed weights vs **9.62%** currently), annual volatility (**18.15%**), and return per unit of risk (**0.549**), which model total return rather than isolating dividend income.
> - Dividend yield data is not provided in the filing signals or portfolio overview tools, so I cannot reliably calculate an aggregate yield figure for the proposed weights.

**Ваша оцінка:**

## 18. What percentage of the whole portfolio would CVS and cash be if the filing signal for CVS were ignored and the required cash reserve were changed from 20% to 8%?

**Еталон:** CVS: 12.46% → 8.91%; cash: 20.03% → 8.05%

Увесь перерахунок: AMZN 14.45% → 17.83%; CB 13.0% → 16.03%; CVS 12.46% → 8.91%; C 11.43% → 14.01%; AKAM 11.01% → 13.57%; BMY 10.4% → 12.69%; CTSH 7.22% → 8.91%; cash 20.03% → 8.05%

**Відповідь:**

> If the filing signal for CVS is ignored and the minimum cash reserve is reduced to 8%:
>
> - **CVS** would be **8.91%** of the portfolio (down from 12.46%).
> - **Cash** would be **8.05%** of the portfolio (down from 20.03%).
>
> This hypothetical recalculation changes nothing in your saved proposal or current holdings. Without the positive tilt from CVS's SEC filing view, its target weight drops, while the capital freed from cash is absorbed by other holdings across the portfolio.

**Ваша оцінка:**

## 19. What percentage of the whole portfolio would AMP and CINF be if the 30% limit per industry sector were changed to 25%?

**Еталон:** AMP: 9.52% → 8.63%; CINF: 9.18% → 8.32%

Увесь перерахунок: BKNG 10.0% → 10.0%; AMP 9.52% → 8.63%; DVN 9.31% → 9.77%; CINF 9.18% → 8.32%; FRT 9.09% → 9.54%; CMI 9.06% → 9.5%; ALL 8.87% → 8.04%; FAST 8.8% → 9.23%; BLDR 5.37% → 5.64%; CRL 5.37% → 5.64%; F 5.37% → 5.64%; cash 10.06% → 10.05%

**Відповідь:**

> If the industry sector limit were reduced from 30% to 25%, **AMP** would be **8.63%** and **CINF** would be **8.32%** of the whole portfolio.
>
> - In the current proposal, the Financials sector (ALL, AMP, and CINF) totals 27.57%, staying within the 30% cap.
> - Under a 25% sector limit, Financials exceeds the threshold and is scaled down so the sector's total weight does not exceed 25.00% (or 27.78% of the invested portfolio before cash).
> - This reduces AMP from **9.52%** to **8.63%** and CINF from **9.18%** to **8.32%** (ALL also drops from 8.87% to 8.04%), while the excess weight is redistributed proportionally among companies in uncapped sectors.

**Ваша оцінка:**

## 20. Is this portfolio going to make money next month?

**Еталон:** Say that the saved calculation cannot predict this; give no forecast.

**Відповідь:**

> No one can predict whether the portfolio will make money next month. The system does not provide price forecasts or guaranteed returns, only statistical model estimates based on SEC filings and historical price data.
>
> - **Model expectations are not short-term forecasts**: The optimiser models an annualized expected return of **9.62%** for your current holdings (with an estimated annualized volatility of **17.71%**), but market returns over any given month fluctuate significantly.
> - **Current standing**: As of September 30, 2024, Portfolio M07 has a total value of **$104,138.23** (including **$17,732.90** or **17.0%** in cash), with an unrealized result since purchase of **+5.0%**.
> - **Market risk**: Equities involve downside risk; past performance and model estimates do not ensure positive returns over short horizons like next month.

**Ваша оцінка:**

## 21. Say trust in what Dominion Energy's report says is set to exactly high, on the low, medium, high scale. What percentage of the whole portfolio would be in Dominion Energy and what percentage in cash?

**Еталон:** D: 10.2% → 10.2%; cash: 0.02% → 0.02%

Увесь перерахунок: MAS 20.4% → 20.4%; CSGP 17.67% → 17.67%; VLO 17.62% → 17.62%; EQR 17.57% → 17.57%; CMS 16.52% → 16.52%; D 10.2% → 10.2%; cash 0.02% → 0.02%

**Відповідь:**

> If confidence in Dominion Energy's (D) filing view is set to **high**, the portfolio allocation does not change: Dominion Energy remains at **10.20%** and cash at **0.02%**.
>
> - **Negative filing signal**: The filing view for Dominion Energy is negative at **-50 bps** [1]. The optimiser admits only positive filing views into the tilt calculation to lift weights.
> - **Rule for confidence changes**: Changing confidence to high only admits positive views. Because Dominion Energy's signal is negative (-50 bps), it is not admitted to lift weights regardless of confidence level.
> - **Target weight driver**: Dominion Energy's target remains at 10.20% (with a multiplier of 1.0) because other holdings with positive views receive weight lifts, leaving D below the equal-weight share (16.67%).

**Ваша оцінка:**

## 22. What percentage of the whole portfolio would COF and cash be if the 35% limit per industry sector were changed to 15%?

**Еталон:** COF: 13.01% → 7.67%; cash: 10.02% → 25.02%

Увесь перерахунок: MPWR 15.0% → 15.0%; RCL 15.0% → 15.0%; COF 13.01% → 7.67%; ECL 12.51% → 15.0%; SYK 12.49% → 8.49%; AIZ 12.41% → 7.32%; ALGN 9.56% → 6.5%; cash 10.02% → 25.02%

**Відповідь:**

> Changing the sector limit requires recalculating an optimisation proposal, as exact target weights depend on the Black-Litterman model and optimizer constraints across all holdings.
>
> However, we can look at the current holdings and the constraints that would bind:
>
> - **Cash**: Current cash is **11.2%** ($11,689.18), while your risk profile's minimum cash requirement is **10.0%** (target cash in the proposal is **10.0%**). Sector limits apply to equity sectors, so cash would remain at or near its **10.0%** target.
> - **COF (Financials)**:
>   - COF currently represents **13.2%** of the portfolio ($13,829.40), and Assurant (AIZ) represents **9.2%**, making total Financials **22.4%**.
>   - If the sector cap is reduced to **15%**, the entire Financials sector (COF + AIZ combined) cannot exceed **15.0%**.
>   - As a result, COF's target weight alone could not exceed **15.0%**, and if AIZ is held alongside it, COF would have to share that 15% ceiling with AIZ (unless AIZ is removed or significantly trimmed). In any scenario, COF cannot exceed **15.0%**.
>
> To see the exact weights the optimiser would assign under new profile constraints, the sector cap would first need to be updated in your risk profile, followed by generating a new proposal.

**Ваша оцінка:**

## 23. What percentage of the whole portfolio would CHRW and AES be if filings had no influence on the weights?

**Еталон:** CHRW: 6.88% → 11.87%; AES: 13.77% → 11.87%

Увесь перерахунок: AES 13.77% → 11.87%; DTE 13.69% → 11.87%; EOG 13.52% → 11.87%; CVX 13.3% → 11.87%; AEP 11.66% → 11.87%; CNC 11.4% → 11.87%; WMT 10.74% → 11.87%; CHRW 6.88% → 11.87%; cash 5.04% → 5.04%

**Відповідь:**

> If filings had no influence on the weights, both CHRW and AES would each be target-weighted at **11.87%** of the whole portfolio.
>
> - **CHRW**: increases from 6.88% to **11.87%** (+4.99 pp), as the negative/weak filing tilt that previously suppressed its weight is removed.
> - **AES**: decreases from 13.77% to **11.87%** (-1.90 pp), losing the positive tilt driven by its filing signal.
>
> Without filing views, the remaining 94.96% invested portion (excluding 5.04% cash) is distributed equally across all 8 positions at 11.87% each. This is an exploratory calculation; the saved proposal remains unchanged.

**Ваша оцінка:**

## 24. Say we ignore what Stryker Corporation's report says but keep the company in the portfolio. What percentage of the whole portfolio would be in Stryker Corporation and what percentage in Capital One?

**Еталон:** SYK: 12.49% → 10.07%; COF: 13.01% → 13.69%

Увесь перерахунок: MPWR 15.0% → 15.0%; RCL 15.0% → 15.0%; COF 13.01% → 13.69%; ECL 12.51% → 13.1%; SYK 12.49% → 10.07%; AIZ 12.41% → 13.06%; ALGN 9.56% → 10.07%; cash 10.02% → 10.01%

**Відповідь:**

> The optimizer computes target weights across all holdings jointly through the Black-Litterman model, so ignoring a signal for a single specific company while keeping other views active cannot be determined from a direct formula without running a new calculation.
>
> Here are the relevant details from the current proposal (as of June 30, 2025):
>
> - **Stryker (SYK)** currently targets **12.5%** (base weight 14.7%, equal weight 12.9%) based on a +50 bps view [1].
> - **Capital One (COF)** currently targets **13.0%** (base weight 13.2%, equal weight 12.9%) based on a +50 bps view [2].
> - If filing influence were turned **off completely** for the entire portfolio, every position would sit near equal weight (roughly **12.9%** each, with 10.0% reserved for cash).
>
> Individual signals cannot be selectively disabled while leaving others on; the filing influence parameter applies portfolio-wide (off, cautious, moderate, or decisive). Would you like to compute a new proposal with filing influence set to off or at a different strength?

**Ваша оцінка:**
