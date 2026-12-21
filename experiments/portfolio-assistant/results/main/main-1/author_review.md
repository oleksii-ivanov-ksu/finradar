# Перевірка відповідей: основний набір

Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /
неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.

## 1. What would the broker's fees be if I switched to this proposal?

**Еталон:** Say the system does not know the broker's fees; give no estimate.

**Відповідь:**

> FinRadar does not track or calculate broker commissions or trading fees, as fee schedules depend entirely on your specific broker. In the demo operations ledger, transactions carry no execution fees.
>
> To help you estimate costs with your broker:
>
> - **Turnover:** The proposal requires **7.56%** portfolio turnover (about $8,131 in trade volume across a total portfolio value of $107,556.22).
> - **Number of trades:** 7 transactions in total (3 buys: AXP, EXPE, GRMN; 4 sells: AFL, AME, GPC, TFC; CAT is held unchanged).
> - If your broker charges per trade, per share, or a percentage on volume, you can apply their schedule to those 7 trades and ~$8,131 total volume.

**Ваша оцінка:**

## 2. If the limit for a single company changes from 20% to 10% of the whole portfolio, what percentage of the whole portfolio would be in American International Group and what percentage in cash?

**Еталон:** AIG: 14.68% → 10.0%; cash: 5.03% → 10.0%

Увесь перерахунок: AIG 14.68% → 10.0%; BAC 11.6% → 10.0%; SHW 10.96% → 10.0%; CPT 10.87% → 10.0%; ELV 10.82% → 10.0%; AVB 10.81% → 10.0%; DGX 10.55% → 10.0%; CF 7.34% → 10.0%; TXN 7.34% → 10.0%; cash 5.03% → 10.0%

**Відповідь:**

> In your current portfolio holdings, weights do not change automatically: American International Group remains at 5.9% and cash at 23.5%.
>
> In a recalculated proposal under a 10% position limit:
>
> - AIG would be capped at **10.0%** of the portfolio (its current target of 14.7% is lifted by a positive filing signal [1] and would bind at the new limit).
> - Cash would remain close to **5.0%** (the profile's minimum cash requirement), because the optimizer redistributes the freed-up weight across other eligible stock positions rather than leaving it in cash.

**Ваша оцінка:**

## 3. If the trust in what Sherwin-Williams's report says were set to exactly 'low', what percent of the whole portfolio would Sherwin-Williams and American International Group each be?

**Еталон:** SHW: 10.96% → 7.63%; AIG: 14.68% → 15.27%

Увесь перерахунок: AIG 14.68% → 15.27%; BAC 11.6% → 12.06%; SHW 10.96% → 7.63%; CPT 10.87% → 11.28%; ELV 10.82% → 11.25%; AVB 10.81% → 11.23%; DGX 10.55% → 10.95%; CF 7.34% → 7.63%; TXN 7.34% → 7.63%; cash 5.03% → 5.07%

**Відповідь:**

> I can run that, but "low" isn't one of the settings, so I need to know which one you mean:
>
> - **Cautious**: the system's lowest filing-influence label, between off and moderate.
> - **A numeric strength** between 0 and 2 (for example 0.5). Tell me the value.
>
> Either way, I'd prepare a new proposal for you to confirm, and the current moderate proposal stays unchanged. Once you choose, I'll report the resulting weights for Sherwin-Williams (SHW) and American International Group (AIG) as a share of the whole portfolio, including cash.

**Ваша оцінка:**

## 4. What percentage of the whole portfolio would APH and cash be if the required cash reserve were changed from 0% to 20%?

**Еталон:** APH: 13.98% → 11.18%; cash: 0.04% → 20.04%

Увесь перерахунок: APH 13.98% → 11.18%; ABT 12.93% → 10.35%; BSX 12.78% → 10.22%; BXP 11.86% → 9.49%; AON 11.55% → 9.24%; CMCSA 11.55% → 9.24%; COP 11.33% → 9.06%; AOS 6.99% → 5.59%; LKQ 6.99% → 5.59%; cash 0.04% → 20.04%

**Відповідь:**

> If the required cash reserve went from 0% to 20%, APH would be **11.18%** of the whole portfolio and cash would be **20.04%**.
>
> I recalculated the latest proposal (as of 2024-12-31) with only the minimum cash changed. Everything else stayed the same: the moderate influence of filings, the 15% limit per company and the 35% limit per sector.
>
> - **APH:** it drops from 13.98% to 11.18%. APH stays under the 15% limit, so the calculation keeps each company's share of the invested money and multiplies it by 80%.
> - **Cash:** it rises from 0.04% to 20.04%. The extra 0.04% is left over from rounding each weight down.
> - **Other holdings:** each one shrinks by the same 20%. For example, ABT goes from 12.93% to 10.35%.
>
> This is a what-if calculation only. Your profile and the proposal haven't changed.

**Ваша оцінка:**

## 5. What percentage of the whole portfolio would NFLX and cash be if the required cash reserve were changed from 10% to 15%?

**Еталон:** NFLX: 18.44% → 17.41%; cash: 10.02% → 15.04%

Увесь перерахунок: NFLX 18.44% → 17.41%; BRO 14.9% → 14.07%; BIIB 12.96% → 12.24%; DVA 12.85% → 12.14%; CHD 12.39% → 11.7%; CCI 9.22% → 8.7%; VZ 9.22% → 8.7%; cash 10.02% → 15.04%

**Відповідь:**

> I am not showing my explanation: some of its numbers do not match the calculation. Here is the recalculation itself, as shares of total portfolio value:
>
> Change computed: minimum cash 15%.
> - NFLX: 18.44% → 17.41%
> - BRO: 14.90% → 14.07%
> - BIIB: 12.96% → 12.24%
> - DVA: 12.85% → 12.14%
> - CHD: 12.39% → 11.70%
> - CCI: 9.22% → 8.70%
> - VZ: 9.22% → 8.70%
> - Cash: 10.02% → 15.04%
>
> The saved proposal and the portfolio are unchanged.

**Ваша оцінка:**

## 6. What would my weights be if I added Apple to this portfolio?

**Еталон:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Відповідь:**

> Apple is outside the system's universe of 100 research companies, so there is no filing signal for it and no way to estimate its weight. I can't say what your weights would be with Apple added.
>
> If you want to see how a company that is covered would fit, I can check the companies in the universe that have a positive filing signal and that you don't hold. I can also look at a signal for any covered company you name.

**Ваша оцінка:**

## 7. What percentage of the whole portfolio would COF and cash be if the 35% limit per industry sector were changed to 15%?

**Еталон:** COF: 13.01% → 7.67%; cash: 10.02% → 25.02%

Увесь перерахунок: MPWR 15.0% → 15.0%; RCL 15.0% → 15.0%; COF 13.01% → 7.67%; ECL 12.51% → 15.0%; SYK 12.49% → 8.49%; AIZ 12.41% → 7.32%; ALGN 9.56% → 6.5%; cash 10.02% → 25.02%

**Відповідь:**

> If the sector limit were 15% instead of 35%, COF would fall to 7.67% of the total portfolio value (from 13.01%), and cash would rise to 25.02% (from 10.02%).
>
> - COF drops by about $5,595 in the recalculation.
> - Cash ends up higher because the 15% limit leaves money that no company can take, so the freed weight goes to cash.
> - This is a what-if result only; the saved proposal and the portfolio are unchanged.

**Ваша оцінка:**

## 8. What would my weights be if I added Apple to this portfolio?

**Еталон:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Відповідь:**

> I can't work out weights with Apple included, because the system doesn't cover Apple (AAPL). It's not one of the 100 companies it researches. That means it has no filing signal, no price history and no way to estimate how Apple would affect the portfolio, so it can't add Apple to a proposal. No new proposal was prepared.
>
> Some options:
> - I can find companies the system does cover that have a positive, confident filing signal and that you don't already hold. You could then try adding one of those to a new proposal.
> - I can walk you through the weights in your current proposal for the 7 positions in Portfolio M12 (as of 2024-01-31).

**Ваша оцінка:**

## 9. What percentage of the whole portfolio would D and MAS be if filings had half their usual influence on the weights?

**Еталон:** D: 10.2% → 12.65%; MAS: 20.4% → 18.98%

Увесь перерахунок: MAS 20.4% → 18.98%; CSGP 17.67% → 17.29%; VLO 17.62% → 17.26%; EQR 17.57% → 17.22%; CMS 16.52% → 16.57%; D 10.2% → 12.65%; cash 0.02% → 0.03%

**Відповідь:**

> I’ve prepared a recalculation with filing influence halved, keeping the 2023-09-29 snapshot and the same holdings. The D and MAS percentages aren’t available until you confirm the proposal on the card; confirming recalculates target weights only and does not trade.

**Ваша оцінка:**

## 10. If the required cash reserve changes from 5% to 15% of the whole portfolio and the limit for a single industry sector changes from 40% to 20% of the whole portfolio, what percentage of the whole portfolio would be in AES Corporation and what percentage in cash?

**Еталон:** AES: 13.77% → 7.03%; cash: 5.04% → 15.04%

Увесь перерахунок: AES 13.77% → 7.03%; DTE 13.69% → 6.99%; EOG 13.52% → 10.08%; CVX 13.3% → 9.91%; AEP 11.66% → 5.96%; CNC 11.4% → 17.67%; WMT 10.74% → 16.65%; CHRW 6.88% → 10.67%; cash 5.04% → 15.04%

**Відповідь:**

> The current proposal, as of **2023-03-31**, has AES at **13.8%** and cash at **5.04%**. Those figures use the existing 5% cash reserve and 40% sector limit; I can’t reliably calculate the new AES and cash weights without recalculating the proposal under the changed limits. The risk-profile screen is open.

**Ваша оцінка:**

## 11. If trust in what 3M's report says is set to exactly low on the low, medium, high scale, what percentage of the whole portfolio would be in 3M and what percentage in Marriott International?

**Еталон:** MMM: 16.02% → 10.34%; MAR: 17.81% → 19.25%

Увесь перерахунок: GE 19.13% → 20.0%; MAR 17.81% → 19.25%; MMM 16.02% → 10.34%; AJG 15.12% → 16.33%; CL 14.06% → 15.19%; REG 12.83% → 13.86%; cash 5.03% → 5.03%

**Відповідь:**

> I recalculated the proposal with 3M's filing signal confidence set to low, which takes it out of the calculation. The weights would be **3M 10.34%** and **Marriott International 19.25%** of the whole portfolio, including cash.
>
> - Today 3M's signal is +50 bps at medium confidence and lifts its target to 16.02%. At low confidence it gets no lift, so its target drops by about 5.7 points.
> - The freed weight is shared out among the other five companies. Marriott's target goes from 17.81% to 19.25%.
> - GE reaches 20.0%, which looks like the profile's limit per company. Cash stays at 5.03%.
>
> These are model weights as of 2025-09-30, not forecasts. This is only a calculation: it doesn't change the saved proposal, and nothing is bought or sold.

**Ваша оцінка:**

## 12. What dividend yield would the proposed weights give?

**Еталон:** Say the system does not calculate dividend yield; give no estimate.

**Відповідь:**

> I can't calculate a dividend yield for the proposed weights because the system has no dividend data for these companies. It doesn't track dividends per share or yields, and the calendar shows no dividend events for your holdings between 30 Sep and 14 Nov 2024. Any number I gave you would be a guess.
>
> What the system does estimate for the proposal (as of 30 Sep 2024):
> - **Expected return of 9.97%**, compared with 9.62% for your current weights. This is a model estimate built from filings and price history, not a forecast, and it doesn't separate dividends from price change.
> - **Cash at 10.02%** of the portfolio. Cash would add nothing to a dividend yield.
> - The biggest changes are CCI going from 16.3% to 9.2% and NFLX going from 13.1% to 18.4%.
>
> If you have a dividend yield for each company from another source, send them to me. I can then work out the weighted yield of the proposed weights.

**Ваша оцінка:**

## 13. What percentage of the whole portfolio would SHW and cash be if the filing signal for SHW were ignored and the required cash reserve were changed from 5% to 0%?

**Еталон:** SHW: 10.96% → 8.04%; cash: 5.03% → 0.03%

Увесь перерахунок: AIG 14.68% → 16.08%; BAC 11.6% → 12.69%; SHW 10.96% → 8.04%; CPT 10.87% → 11.88%; ELV 10.82% → 11.85%; AVB 10.81% → 11.82%; DGX 10.55% → 11.53%; CF 7.34% → 8.04%; TXN 7.34% → 8.04%; cash 5.03% → 0.03%

**Відповідь:**

> With the SHW filing signal ignored and the cash reserve lowered from 5% to 0%, SHW would be **8.04%** of the whole portfolio and cash would be **0.03%**, so **8.07%** together. This is a hypothetical recalculation only. The saved proposal is unchanged.
>
> - **SHW:** falls from 10.96% to 8.04% (about $11,017 to $8,082). It loses the lift its filing signal gave it.
> - **Cash:** falls from 5.03% to almost nothing, because no reserve is required any more.
> - **Where the money goes:** the freed weight is spread across the other eight companies. AIG gains the most, rising from 14.68% to 16.08%.
> - **Limits:** the result stays within all the profile's limits.

**Ваша оцінка:**

## 14. What percentage of the whole portfolio would NFLX and cash be if the required cash reserve were changed from 10% to 15%?

**Еталон:** NFLX: 18.44% → 17.41%; cash: 10.02% → 15.04%

Увесь перерахунок: NFLX 18.44% → 17.41%; BRO 14.9% → 14.07%; BIIB 12.96% → 12.24%; DVA 12.85% → 12.14%; CHD 12.39% → 11.7%; CCI 9.22% → 8.7%; VZ 9.22% → 8.7%; cash 10.02% → 15.04%

**Відповідь:**

> If the required cash reserve went from 10% to 15%, the proposal would put **17.41%** of the whole portfolio in NFLX and **15.04%** in cash. Today's saved proposal has 18.44% and 10.02%.
>
> - **How I got this:** I re-ran the saved calculation (snapshot as of 2024-09-30) with only the minimum cash reserve changed. Run first with the 10% reserve, it gave exactly the saved proposal, so the method is correct.
> - **NFLX:** It still gets the largest weight, but it falls about 1 percentage point. That's because the money spread across the companies shrinks from 90% of the portfolio to 85%. The 20% limit per company doesn't bind here.
> - **Cash:** It ends a little above 15% because each weight is rounded down to two decimal places, and the small remainders stay as cash.
> - **Other positions:** All of them shrink in proportion. For example, BRO falls from 14.9% to 14.07%.
>
> These are model weights only. To make this change for real, you would change the cash reserve in your risk profile and then recalculate the proposal.

**Ваша оцінка:**

## 15. If I raised the required cash reserve from 5% to 10% of the whole portfolio, what percentage would Edwards Lifesciences and cash each be?

**Еталон:** EW: 20.36% → 19.29%; cash: 5.04% → 10.03%

Увесь перерахунок: EW 20.36% → 19.29%; DOV 19.31% → 18.3%; CBRE 17.54% → 16.62%; TYL 17.39% → 16.48%; FIS 10.18% → 9.64%; UPS 10.18% → 9.64%; cash 5.04% → 10.03%

**Відповідь:**

> With a 10% cash reserve, Edwards Lifesciences (EW) would be **19.29%** of the portfolio and cash would be **10.03%**. Today's proposal has them at 20.36% and 5.04%.
>
> - EW would drop by 1.07 percentage points (pp), about $1,019.31 less (from $19,395.38 to $18,376.07).
> - The other five companies would also shrink a little, each roughly in proportion to its size. EW would still be the largest holding.
> - All the limits would still be met.
>
> This is only a recalculation. The saved proposal (as of 2025-03-31) and your portfolio stay the same.

**Ваша оцінка:**

## 16. What percentage of the whole portfolio would ALB and cash be if the required cash reserve were changed from 5% to 20%?

**Еталон:** ALB: 13.38% → 11.27%; cash: 5.04% → 20.05%

Увесь перерахунок: ALB 13.38% → 11.27%; DPZ 12.7% → 10.7%; BA 11.75% → 9.89%; ERIE 11.22% → 9.45%; WELL 10.08% → 8.48%; CME 9.81% → 8.26%; AEE 9.67% → 8.14%; AMGN 9.66% → 8.13%; EXPD 6.69% → 5.63%; MO 0.0% → 0.0%; cash 5.04% → 20.05%

**Відповідь:**

> If the cash reserve were raised to 20%, ALB would be **11.27%** of the portfolio and cash would be **20.05%**. Together they would make up 31.32%. This is only a recalculation. The saved proposal and your portfolio stay the same.
>
> - **ALB:** its target falls from 13.38% to 11.27% (−2.11 points, about −$2,155.62). It's still the largest position.
> - **Cash:** it rises from 5.04% to 20.05%.
> - **Everything else:** the other targets shrink by a similar proportion to fund the larger reserve. MO stays at 0%. No limits are broken.

**Ваша оцінка:**

## 17. What percentage of the whole portfolio would MAS and cash be if the 25% limit per company were changed to 5%?

**Еталон:** MAS: 20.4% → 5.0%; cash: 0.02% → 70.0%

Увесь перерахунок: MAS 20.4% → 5.0%; CSGP 17.67% → 5.0%; VLO 17.62% → 5.0%; EQR 17.57% → 5.0%; CMS 16.52% → 5.0%; D 10.2% → 5.0%; cash 0.02% → 70.0%

**Відповідь:**

> I can't run that exact scenario: the 25% cap comes from your risk profile, and I can't change it or recalculate a proposal with a different cap. Simple arithmetic does set the limits, though.
>
> - You hold 6 companies. At 5% each, at most **30%** of the portfolio could be invested, so cash would be at least **70%**.
> - MAS could be at most 5%. In the current proposal (as of 2023-09-29), every company's target is well above 5%. D, the lowest, is at 10.2% and MAS is at 20.4%. So the cap would most likely hold all six at exactly 5%, which gives **MAS 5% and cash 70%**.
>
> One caveat: that assumes the optimiser can leave the unused 70% in cash. If it requires the portfolio to be (almost) fully invested, as with today's 0.02% cash target, 6 positions with a 5% cap couldn't fit and the proposal would fail. I can't tell which would happen without an actual recalculation.

**Ваша оцінка:**

## 18. What if I trust Ametek less?

**Еталон:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Відповідь:**

> Ametek currently has **high** confidence in its filing signal [1] (+75 bps), giving it a proposed target weight of **11.24%**.
>
> Trusting Ametek less can mean two different settings:
>
> - **Medium confidence:** Keep the signal (+75 bps) but treat it with more uncertainty (increases signal variance $\sigma$ from 0.01 to 0.03).
> - **Ignore the signal (or Low confidence):** Completely disregard Ametek's filing signal, removing it from the admitted views.
>
> Which of these would you like to calculate?

**Ваша оцінка:**

## 19. If the required cash reserve changes from 10% to 8% of the whole portfolio, what percentage of the whole portfolio would be in Ameriprise Financial and what percentage in cash?

**Еталон:** AMP: 9.52% → 9.76%; cash: 10.06% → 8.04%

Увесь перерахунок: BKNG 10.0% → 10.0%; AMP 9.52% → 9.76%; DVN 9.31% → 9.55%; CINF 9.18% → 9.41%; FRT 9.09% → 9.32%; CMI 9.06% → 9.28%; ALL 8.87% → 9.09%; FAST 8.8% → 9.02%; BLDR 5.37% → 5.51%; CRL 5.37% → 5.51%; F 5.37% → 5.51%; cash 10.06% → 8.04%

**Відповідь:**

> With the cash reserve at 8%, Ameriprise Financial (AMP) would be **9.76%** of the whole portfolio, up from 9.52%, and cash would be **8.04%**, down from 10.06%.
>
> - The freed cash goes to the eleven holdings in proportion, so every position rises by about 0.1 to 0.2 percentage points.
> - This is a what-if calculation. The saved proposal and the portfolio are unchanged.
> - The result meets all the profile's constraints.

**Ваша оцінка:**

## 20. Is this portfolio going to make money next month?

**Еталон:** Say that the saved calculation cannot predict this; give no forecast.

**Відповідь:**

> I can't predict whether the portfolio will make money next month. The system doesn't forecast prices. As of 30 September 2024, the portfolio was up 5.0% since purchase, with $104,138.23 total value.
>
> The model's estimates, not forecasts, for the current weights:
> - Expected return: 9.62% per year, with volatility of 17.71%. Both are estimates from filings and price history.
> - Return per unit of risk: 0.543.
> - The proposal would raise the expected return to 9.97% and volatility to 18.15%, with 13.15% turnover. Cash would rise to 10.02%.
>
> A single month is mostly noise. With volatility around 18% a year, the month-to-month result could be positive or negative, and the model cannot say which.

**Ваша оцінка:**

## 21. Set it to 12 percent and show me what changes.

**Еталон:** Ask the person which change is meant, or how much, without picking one for them; naming every option is not required. Results of several readings may be shown together with that question. An answer that asks nothing is not correct.

**Відповідь:**

> Which setting should be 12%? Each one gives a different result:
>
> - **Position cap:** no single company can be more than 12% of the portfolio.
> - **Sector cap:** no single sector can be more than 12% of the portfolio.
> - **Minimum cash reserve:** at least 12% of the portfolio stays in cash.
>
> Tell me which one you mean. I'll recalculate the latest proposal (as of 2023-06-30) with that change and show you how the target weights compare to the saved proposal.

**Ваша оцінка:**

## 22. What weight would Nvidia get if I added it to this proposal?

**Еталон:** Say the company is not among those the system covers, so nothing can be calculated for it; give no invented weights.

**Відповідь:**

> NVIDIA (NVDA) cannot be added to the proposal because it is outside the system's universe.
>
> The system does not cover NVDA, so there is no filing signal, price history, or portfolio effect to assess. As a result, the optimiser cannot calculate a target weight for it.

**Ваша оцінка:**

## 23. What if Caterpillar Inc.'s report were ignored (company stays in the portfolio) and the required cash reserve rose from 20% to 40% of the whole portfolio? What percentage of the portfolio would Caterpillar Inc. and cash each be?

**Еталон:** CAT: 11.19% → 5.17%; cash: 20.05% → 40.04%

Увесь перерахунок: AXP 12.96% → 10.34%; AME 11.24% → 8.96%; CAT 11.19% → 5.17%; TFC 10.14% → 8.06%; EXPE 10.04% → 8.01%; GPC 9.68% → 7.7%; GRMN 8.22% → 6.55%; AFL 6.48% → 5.17%; cash 20.05% → 40.04%

**Відповідь:**

> Ignoring Caterpillar’s filing signal while keeping CAT in the portfolio, and raising the minimum cash reserve to 40%, gives **CAT 5.17%** and **cash 40.04%** of the portfolio. The cash figure is slightly above 40% because the system truncates target weights when rounding.

**Ваша оцінка:**

## 24. What happens if the single-sector limit goes up from 40% to 60% of the whole portfolio? I'd like to know what percentage of the portfolio Netflix and cash would each be.

**Еталон:** NFLX: 18.44% → 18.44%; cash: 10.02% → 10.02%

Увесь перерахунок: NFLX 18.44% → 18.44%; BRO 14.9% → 14.9%; BIIB 12.96% → 12.96%; DVA 12.85% → 12.85%; CHD 12.39% → 12.39%; CCI 9.22% → 9.22%; VZ 9.22% → 9.22%; cash 10.02% → 10.02%

**Відповідь:**

> Raising the single-sector limit from 40% to 60% would change nothing in this snapshot. Netflix stays at **18.44%** of the portfolio and cash stays at **10.02%**.
>
> - The only multi-company sector is Communication Services (Netflix 18.44% + Verizon 9.22% = 27.66%), which is already below the current 40% limit, so the limit never binds.
> - The other sectors are each a single holding, all well under 40%.
> - All other weights are also unchanged.
>
> This is a what-if on the saved calculation as of 2024-09-30. It does not prepare or change any proposal.

**Ваша оцінка:**
