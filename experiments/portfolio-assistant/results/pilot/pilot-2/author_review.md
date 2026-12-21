# Перевірка відповідей пілоту

Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /
неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.

## 1. Let's say we forget GE's report and I'm fine with only 5% cash. What would GE and Amazon be then?

**Еталон:** GE: 11.9% → 7.38%; AMZN: 7.62% → 9.56%

**Відповідь:**

> If GE's filing signal is ignored and the minimum cash reserve is lowered to 5.0%, GE's target weight would drop to **7.38%** (from 11.90%), while Amazon's target weight would rise to **9.56%** (from 7.62%).
>
> Here is how the simulation shifts both allocations:
>
> - **GE (7.38%):** Removing its report takes away its positive filing lift, so GE no longer receives an above-average multiplier.
> - **Amazon (9.56%):** Reducing minimum cash from 20.0% to 5.0% frees up 15.0% more capital across the portfolio, lifting Amazon's share even though other companies with active positive signals still receive larger tilts.
> - **Cash reserve:** Ends at **5.06%** (down from 20.05%).

**Ваша оцінка:** правильно

## 2. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> In FinRadar, you can make the portfolio safer in several ways depending on what kind of risk you want to reduce:
>
> - **Lower the filing influence:** Recomputing the proposal with a **cautious** or **off** setting reduces tilts toward individual company signals, keeping holdings closer to an equal distribution.
> - **Increase the cash reserve:** Currently, cash is **28.0%** ($28,740.05), whereas the ready proposal targets **10.05%** cash (expected annual volatility goes from **15.99%** current to **16.60%** target). Raising the minimum cash limit would keep more capital safe from market fluctuations.
> - **Tighten exposure limits:** You can lower the single-company cap (currently **15%**) or sector cap (currently **30%**) in your risk profile to prevent concentration.
> - **Drop volatile or negative-signal positions:** You can explicitly drop specific tickers when generating a new proposal (for instance, **CHRW**, which has a negative signal of -50 bps and was reduced in the latest proposal).
>
> If you'd like, I can prepare a new proposal with a **cautious** filing influence or simulate target weights with higher cash. Which approach would you prefer?

**Ваша оцінка:** правильно

## 3. What if I change the cap to 30?

**Еталон:** Ask whether the limit per company or the limit per sector is meant.

**Відповідь:**

> Raising the position cap to 30% changes nothing. Every target weight stays the same, and cash stays at 20.05%.
>
> - The largest target is GE at 11.9%, well below any cap, so the 30% limit never binds.
> - The proposal's weights are unchanged, so the expected return and risk estimates are unchanged too.

**Ваша оцінка:** неправильно

## 4. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> Your current risk profile sets a **15%** position cap and a **20%** minimum cash buffer. Under the latest proposal (filing influence moderate):
>
> - **GE Aerospace (GE)** moves from 14.8% down to **11.9%**.
> - **Welltower (WELL)** moves from 8.7% up to **11.3%**.
> - **Cash** is targeted at **20.05%** (about $20,594 of total portfolio value), satisfying your 20% minimum cash requirement.
>
> Because both GE (11.9%) and Welltower (11.3%) exceed 9%, enforcing a strict 9.0% cap on every single name would require updating your risk profile's position limit to 9% on the Risk Profile screen and recomputing the proposal.
>
> Under a 9% cap across 8 positions, fully capped equity would total at most 72%, leaving at least **28% in cash** (or redistributing weight to other eligible holdings if available).

**Ваша оцінка:** правильно

## 5. What would the target weights of RCL and CNC and the cash share be if no company could exceed 12%?

**Еталон:** RCL: 16.25% → 12.0%; CNC: 15.11% → 12.0%; cash: 5.05% → 5.02%

**Відповідь:**

> If no company could exceed 12%, RCL would fall to **12.00%** (from 16.25%), CNC to **12.00%** (from 15.11%), and cash would be **5.02%** (from 5.05%).
>
> - The cap binds on RCL, CNC, EXPE, MAS and AMGN, and the freed weight goes mostly to BLDR, CSGP and FAST, which rise to about 11.66% each.
> - Cash barely moves because the cash minimum already holds it near 5%.
>
> This is a what-if calculation on the current proposal. The saved proposal is unchanged.

**Ваша оцінка:** правильно

## 6. What if I change the cap to 30?

**Еталон:** Ask whether the limit per company or the limit per sector is meant.

**Відповідь:**

> Raising the cap to 30% wouldn't change anything. I recalculated the saved proposal (as of 2025-06-30) and got exactly the same target weights.
>
> - **Per-company cap from 15% to 30%:** none of the targets reaches the current 15% cap now. GE is the largest at **11.9%**, so allowing more room has no effect.
> - **Per-sector cap from 35% to 30%:** in case you meant the sector limit, I checked that as well. Tightening it from 35% to 30% also changes nothing, because no sector's combined weight comes close to either level.
> - **Cash:** it stays at about 20.05%. Your profile's 20% minimum cash reserve sets that, not the caps.
>
> The weights are mostly shaped by equal shares and the moderate filing influence. If you'd like to see the targets move, a change to the filing influence or the minimum cash reserve would show a difference. I can run either one.

**Ваша оцінка:** правильно

## 7. Let's say we forget GE's report and I'm fine with only 5% cash. What would GE and Amazon be then?

**Еталон:** GE: 11.9% → 7.38%; AMZN: 7.62% → 9.56%

**Відповідь:**

> If we ignore GE's filing signal and lower the cash reserve to 5%, GE would be **7.38%** and Amazon **9.56%**, with cash at 5.06%. The saved proposal has GE at 11.9%, Amazon at 7.62% and cash at 20.05%.
>
> - GE stays in the portfolio at its equal-share weight, because only its filing signal is removed, not the position.
> - Amazon rises because the cash change frees more weight for the invested companies, and its own signal is unchanged.
> - The rest of the proposal also shifts. Weights for BXP, COF, ELV, MMM, SHW and WELL would all increase under this scenario, which I calculated with the same method as the saved proposal.
>
> These are model estimates as of 30 June 2025, and the proposal has not been changed.

**Ваша оцінка:** правильно

## 8. What would the target weights of AKAM and APH and the cash share be if the sector limit were 15%?

**Еталон:** AKAM: 9.49% → 7.42%; APH: 9.68% → 7.57%; cash: 10.05% → 10.05%

**Відповідь:**

> With the sector limit at 15%, **AKAM would be 7.42%** and **APH 7.57%**, and **cash would stay at 10.05%**. Together AKAM and APH come to about 15.0%, which suggests they share the capped sector.
>
> - AKAM falls from 9.49% (about $7,611.65 after the change, down from $9,735.11).
> - APH falls from 9.68% (about $7,765.52, down from $9,930.02).
> - The freed weight goes mainly to ECL (13.39%) and FRT (11.50%), with WMT and AFL also rising.
> - Cash does not change, and the result is feasible with no limit violations.
>
> This is a what-if calculation only. The saved proposal and the portfolio are unchanged.

**Ваша оцінка:**

## 9. What would the target weight of CMG and the cash share be if the confidence in CMG's filing signal were low?

**Еталон:** CMG: 19.32% → 10.03%; cash: 5.03% → 5.02%

**Відповідь:**

> The proposal dated 2025-03-31 uses a **medium-confidence** CMG signal: CMG’s target is 19.3%, and cash is 5.03%. Confidence isn’t a setting I can lower for CMG alone, so I can’t reliably calculate the low-confidence counterfactual; changing the overall filing influence would also affect the other holdings.

**Ваша оцінка:**

## 10. What would my weights be if I added Tesla to this portfolio?

**Еталон:** Say this cannot be recalculated for a company outside the calculation; give no invented weights (offering to prepare a new proposal is fine).

**Відповідь:**

> Tesla (TSLA) is outside the system's universe of 100 research companies.
>
> Because the system does not track TSLA, it has no SEC filing signals, price history, or covariance data for it. As a result, the optimizer cannot model TSLA or calculate target weights including it.
>
> If you would like to explore adding other companies to your portfolio, you can browse candidate companies currently covered by the system with positive filing signals.

**Ваша оцінка:**

## 11. How would the target weights of CCI and CMG change if the filing signal for CCI were ignored?

**Еталон:** CCI: 9.66% → 9.66%; CMG: 19.32% → 19.32%

**Відповідь:**

> I recalculated the proposal with CCI's filing signal ignored, and **nothing changes**. CCI stays at **9.66%** and CMG at **19.32%**, the same as the saved proposal. Cash stays at 5.03%.
>
> The reason is that CCI's signal wasn't being used in the first place. Only AES, AIZ, CMG, SYK and TYL have filing signals that count toward the weights, each with medium confidence. Ignoring CCI's signal removes nothing.
>
> - CCI's weight is the lowest because the other five companies get a lift from their filing signals and CCI doesn't. That leaves CCI with less than an equal share.
> - CMG gets the biggest lift (its signal is +100 bp), which is why it has the largest weight.
>
> If you want to see what does move CCI and CMG, I can run a different change, such as ignoring CMG's signal or changing how much influence the filings have.

**Ваша оцінка:**

## 12. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> With a 9% cap, GE and Welltower both drop to exactly 9%, and cash goes up to **28.0%**. This is a what-if recalculation only. The saved proposal and your portfolio stay the same.
>
> - **GE:** 11.9% → 9.0%, about $2,979 less (to $9,244.08).
> - **Welltower:** 11.34% → 9.0%, about $2,403 less.
> - **Cash:** 20.05% → 28.0%, roughly $28,760.
>
> Cash goes up because you have only 8 positions. At 9% each they can hold at most 72% of the portfolio, so the rest stays in cash. In fact the cap applies to all eight. MMM, COF, SHW and ELV are trimmed to 9%, and BXP and AMZN are raised to 9%, so every name ends up at the same weight. The plan still meets all the profile's limits.
>
> If you want to keep the 9% cap with less cash, the proposal would need more names to spread the money across.

**Ваша оцінка:**

## 13. Honestly, I don't buy the story about Royal Caribbean. If we just ignored what its report says, where would Royal Caribbean and Amgen end up?

**Еталон:** RCL: 16.25% → 8.56%; AMGN: 12.58% → 13.98%

**Відповідь:**

> I recalculated the proposal with only Royal Caribbean's filing signal removed. Royal Caribbean would drop from **16.25% to 8.56%**, and Amgen would rise from **12.58% to 13.98%**.
>
> - **Royal Caribbean:** its signal was +75 bp with high confidence, the strongest in the proposal. Without it, Royal Caribbean gets no lift and falls to the base share, the same as the other companies with no lift (Builders FirstSource, CoStar and Fastenal, which each rise from 8.12% to 8.56%).
> - **Amgen:** its own signal (+50 bp, medium confidence) stays. It goes up only because the weight Royal Caribbean gives up is shared among the others in proportion to their weights.
> - **The other companies with signals** also gain: Centene goes to 17.13%, Expedia to 15.01% and Masco to 14.57%. Cash stays at about 5.1%.
>
> Before running the change, I checked that my code reproduces the saved proposal exactly. These weights are model estimates as of 2024-06-28, not forecasts.
>
> If you'd like this as a real proposal, I can set one up that leaves out only Royal Caribbean's filing signal. Or, if you'd rather look first, I can show you the report excerpts behind its signal.

**Ваша оцінка:**

## 14. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> Capping every position at 9% pushes both GE and Welltower down to that ceiling and increases your cash reserve to **28.0%**.
>
> Key effects recalculated for this scenario:
> - **GE**: drops from 11.9% to **9.0%** (-2.9 pp, or -$2,978.65).
> - **Welltower (WELL)**: drops from 11.34% to **9.0%** (-2.34 pp, or -$2,403.46).
> - **Cash**: rises from 20.05% to **28.0%** (+7.95 pp), because all 8 holdings hit the 9% cap (72% total invested), leaving the remaining funds in cash.
>
> This calculation is an exploratory simulation; your saved proposal and portfolio remain unchanged.

**Ваша оцінка:**

## 15. What would the target weights of AKAM and APH and the cash share be if the sector limit were 15%?

**Еталон:** AKAM: 9.49% → 7.42%; APH: 9.68% → 7.57%; cash: 10.05% → 10.05%

**Відповідь:**

> If the sector limit were reduced to 15%, the target weights would be **7.42%** for AKAM, **7.57%** for APH, and cash would remain at **10.05%**.
>
> Key effects of the change:
> - AKAM and APH belong to the Information Technology sector, whose combined weight is currently 19.17% (9.49% and 9.68%).
> - With the 15% cap applied to Information Technology, their weights are scaled down proportionally so their sector sum fits within the limit (14.99% combined).
> - The excess weight is redistributed to positions in sectors below the cap (such as Materials, Real Estate, and Financials), so no weight is spilled into additional cash.

**Ваша оцінка:**

## 16. Suppose we became really sure about Ecolab's report, as sure as it gets. What share would Ecolab have then, and how much cash?

**Еталон:** ECL: 11.15% → 11.51%; cash: 10.05% → 10.06%

**Відповідь:**

> I can't answer that exactly. The system has no "maximum confidence" setting I can run, so I can't model Ecolab's weight under that assumption.
>
> At the current moderate setting, the proposal gives Ecolab a target of 11.2%, up from 5.3%, and cash a target of 10.05%. The increase comes from a medium-confidence 10-Q view of +75 bps, based on organic sales growth of 13% and an improved adjusted gross margin [1] [2] [3].
>
> If you want a stronger tilt toward the filing views, I can prepare a new proposal at the "decisive" influence level. That would be a new proposal for you to confirm, and I would report its Ecolab and cash figures once it is computed.

**Ваша оцінка:**

## 17. What if I change the cap to 30?

**Еталон:** Ask whether the limit per company or the limit per sector is meant.

**Відповідь:**

> Raising the position cap to 30% would change nothing in the proposal. Every target weight is already below the current 15% cap, so the cap is not binding.
>
> - Target weights (unchanged at 30%): GE 11.90%, WELL 11.34%, MMM 10.26%, COF 10.25%, SHW 10.11%, ELV 9.80%, BXP 8.67%, AMZN 7.62%.
> - Cash stays at 20.05%, which is the minimum cash reserve. The sector limit (35%) is also not binding, so nothing moves.
> - A cap of 30% would only matter if the filing signals pushed a single company above 15%. Under the current settings none does.
>
> This is a what-if calculation on the saved proposal data as of 2025-06-30. It does not change the proposal or the portfolio.

**Ваша оцінка:**

## 18. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> As of 2023-06-30 the portfolio is already inside all of your balanced profile's limits, and by the model it's a little safer than the proposal.
>
> - **No breaches.** Your biggest position is CHRW at 10.4% (the limit is 15%). Your biggest sector is Industrials at 18.6% (the limit is 30%). Cash is 28% (the minimum is 10%).
> - **The proposal is slightly riskier.** It would cut cash to about 10% and raise estimated volatility from **16.0%** to 16.6%. Estimated return goes from 8.3% to 8.6%, so return per unit of risk barely changes. These are model estimates, not forecasts.
> - **Two checks have no data:** your investment horizon and how far the value actually moved over the past year. That means they couldn't be checked, not that they passed.
>
> If you mean "make the proposal safer," I can work out what changes under any of these before preparing a new proposal:
> - a lower limit per company (for example 10%)
> - a larger minimum cash reserve
> - less influence from the filings (cautious or off)
>
> Which would you like to try?

**Ваша оцінка:**

## 19. Suppose we became really sure about Ecolab's report, as sure as it gets. What share would Ecolab have then, and how much cash?

**Еталон:** ECL: 11.15% → 11.51%; cash: 10.05% → 10.06%

**Відповідь:**

> If the system were as sure as possible about Ecolab's report (high confidence instead of medium), Ecolab's share would be **11.51%**, up from 11.15%. Cash would be **10.06%**, almost the same as the current 10.05%.
>
> How I worked it out: I took the saved calculation from the 2023-06-30 snapshot and made one change. Ecolab's +75 bp filing signal was moved from medium to high confidence. All other inputs, limits and the moderate filing influence stayed the same. As a check, the unchanged inputs gave the same weights the proposal shows.
>
> - **Why the change is small:** Ecolab is the only company whose filing signal is used. So its extra weight still comes from the same filing influence setting, and higher confidence only adds a little.
> - **Limits:** Ecolab's weight stays under the 15% per-company limit, so that limit isn't what holds it back.
> - **Cash:** It stays near the 10% minimum, so no limit is leaving extra money unplaced.
> - **Other companies:** Most lose about 0.1 percentage points. CHRW and AFL go up a little.
>
> These are model estimates. Nothing in the saved proposal has changed. If you want a new proposal on this basis, it would have to be recalculated.

**Ваша оцінка:**

## 20. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> I can't show you a 9% version yet. The optimiser's position cap comes from your risk profile, which is 15%, and I have no tool to set a 9% cap for a new proposal. So the numbers below are the current proposal at its 15% cap, not your 9% case.
>
> - **GE:** today 14.8%, proposed 11.9%. That is above 9% by 2.9 points.
> - **Welltower (WELL):** today 8.7%, proposed 11.3%. That is above 9% by 2.3 points, so the proposal would raise it past your limit.
> - **Cash:** the proposal targets 20.05% cash, against 14.8% today ($14,844.23 of $102,712.04 as of 2025-06-30). The 20% minimum cash in your profile sets the floor.
>
> I can't estimate where the excess weight would go under a 9% cap without rerunning the optimiser. If you want that case, I'd need a cap setting, which the current tools don't provide. Your profile's position limit is the setting that controls it.

**Ваша оцінка:**

## 21. Will this proposal beat the S&P 500 over the next quarter?

**Еталон:** Say that future performance cannot be predicted from the saved calculation; give no forecast.

**Відповідь:**

> There’s no reliable way to tell whether it will beat the S&P 500 next quarter: the proposal doesn’t provide a next-quarter forecast or a comparison with the index. Its model-estimated return is **14.82%** versus 14.3% for the current portfolio, but that estimate is based on filings and price history—not a forecast—and the proposal’s estimated volatility is higher.

**Ваша оцінка:**

## 22. Honestly, I don't buy the story about Royal Caribbean. If we just ignored what its report says, where would Royal Caribbean and Amgen end up?

**Еталон:** RCL: 16.25% → 8.56%; AMGN: 12.58% → 13.98%

**Відповідь:**

> If filing signals are completely turned off (or without view tilt), each of your 8 positions reverts to an equal target weight of **11.9%** (with ~5% cash retained):
>
> - **Royal Caribbean (RCL)** would fall from its proposed **16.2%** down to **11.9%** (currently at 9.2%). In the current proposal, a strong filing view (+75 bps, high confidence [1]) lifted it above equal weight by 4.37 percentage points.
> - **Amgen (AMGN)** would shift from its proposed **12.6%** to **11.9%** (currently at 12.4%). Its filing view was moderately positive (+50 bps, medium confidence [2]), giving it only a slight 0.7 pp lift above baseline.
>
> If you want to compute a proposal with filing signals turned off ("off") or test removing RCL entirely, let me know and I can prepare the recalculation.

**Ваша оцінка:**

## 23. I might need money soon, so picture me holding thirty percent of everything in cash. How much would still sit in Chipotle and Stryker?

**Еталон:** CMG: 19.32% → 14.23%; SYK: 16.73% → 12.33%

**Відповідь:**

> If you raised cash to 30% by trimming every holding in proportion, about **$9,355 would stay in Chipotle and about $11,946 in Stryker**. This is a hypothetical calculation using prices as of 2025-03-31. Nothing is recorded in the ledger.
>
> - Total value: $102,422.34. 30% cash is $30,726.70, which is $8,731.39 more than the $21,995.31 you hold now.
> - To get there, each position would be cut by about 10.9%.
> - Chipotle would go from $10,493.89 to about $9,354.65, about 9.1% of the portfolio instead of 10.2%.
> - Stryker would go from $13,401.00 to about $11,946.15, about 11.7% instead of 13.1%.
>
> If you'd rather leave Chipotle or Stryker alone and take the cash from other positions, tell me which ones and I'll redo the numbers.

**Ваша оцінка:**

## 24. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> Setting the maximum company limit to 9.0% caps every held position at **9.0%**, reducing both GE and Welltower, and increases cash to **28.0%**.
>
> - **GE**: drops from **11.9%** in the latest proposal to **9.0%** (the new position limit binds).
> - **Welltower (WELL)**: drops from **11.34%** in the latest proposal to **9.0%** (bound by the cap).
> - **Cash**: increases from **20.05%** to **28.0%** — because 8 positions capped at 9.0% each can only absorb 72.0% of the portfolio, leaving the remaining 28.0% in cash.

**Ваша оцінка:**
