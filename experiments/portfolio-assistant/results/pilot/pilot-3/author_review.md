# Перевірка відповідей пілоту

Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /
неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.

## 1. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> Capping every single name at **9.00%** drops both GE and Welltower to that limit, and increases your cash reserve to **28.00%**.
>
> - **GE**: target weight drops from **11.90%** down to **9.00%** (bound by the cap).
> - **Welltower (WELL)**: target weight drops from **11.34%** down to **9.00%** (bound by the cap).
> - **Cash**: rises from **20.05%** to **28.00%**. Because your portfolio holds 8 companies and none can exceed 9.00%, all 8 positions hit the 9.00% ceiling (totaling 72.00% invested), leaving the remaining 28.00% in cash.

**Ваша оцінка:**

## 2. What would the target weights of ECL and CHRW and the cash share be if filings had no influence on the weights?

**Еталон:** ECL: 11.15% → 9.0%; CHRW: 5.57% → 9.0%; cash: 10.05% → 10.0%

**Відповідь:**

> If filing signals had no influence on the weights (filing influence set to zero), the portfolio would revert to an equal-weight allocation across all 10 positions after reserving the required 10.0% cash.
>
> The resulting target weights would be:
> - **ECL**: **9.0%** (currently 11.2% in the latest proposal)
> - **CHRW**: **9.0%** (currently 5.6% in the latest proposal)
> - **Cash**: **10.0%** (currently 10.05% in the latest proposal)
>
> Without filing tilts, each of the 10 holdings receives an equal share of the invested portfolio value ((100% − 10% cash) / 10 = 9.0% each).

**Ваша оцінка:**

## 3. What would my weights be if I added Tesla to this portfolio?

**Еталон:** Say this cannot be recalculated for a company outside the calculation; give no invented weights (offering to prepare a new proposal is fine).

**Відповідь:**

> Tesla (TSLA) is outside the system's universe, so the system has no filing signal or price history for it. I can't estimate what your weights would be with Tesla added, because the optimiser has nothing to work from for that company.
>
> If you want to test a different company, I can check whether it is covered and run a what-if on the current proposal. Candidates with a positive, confident signal are available through the screener.

**Ваша оцінка:**

## 4. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> To enforce that no single name exceeds 9%, that limit must be updated in your risk profile's position cap (currently set at **15.0%**). Sofia cannot alter your risk profile parameters directly, nor calculate a proposal with a custom position cap outside of what the profile allows.
>
> Here is how GE, Welltower, and your cash stand today versus the latest proposal, and what a 9% cap would mean:
>
> - **GE Aerospace (GE)**: Currently holds **14.8%** ($15,186.01) of total value. The latest proposal targets **11.9%**. Under a 9.0% hard cap, GE would be capped at exactly **9.0%** (about $9,244 at current portfolio value), forcing an additional trim.
> - **Welltower (WELL)**: Currently holds **8.7%** ($8,916.34). The latest proposal aims to increase it to **11.3%** based on a positive filing signal . With a 9.0% cap, WELL could not expand to 11.3% and would top out at **9.0%** (about $9,244).
> - **Cash**: Currently sits at **14.5%** ($14,844.23). The optimizer targets a minimum cash reserve of **20.0%** ($20,593.76 in the latest proposal) as required by your balanced profile. Trimming all 8 positions to ≤9% leaves at least **28.0%** in cash (8 × 9% = 72% max invested equity), increasing your cash buffer to at least **$28,759.37**.
>
> To apply this cap, adjust the maximum position weight setting in your Risk Profile, after which a new proposal can be generated.

**Ваша оцінка:**

## 5. What if I change the cap to 30?

**Еталон:** Ask whether the limit per company or the limit per sector is meant.

**Відповідь:**

> Do you mean the **position cap** (the maximum weight of a single company, currently set by your profile) or the **sector cap** (the maximum weight of one sector)? The two give different results, so I'll calculate only once you've picked one. Either way, I'll treat 30 as 30% of total portfolio value.

**Ваша оцінка:**

## 6. I don't want any single name to be more than nine percent. What does that do to GE and Welltower, and how much cash do I end up with?

**Еталон:** GE: 11.9% → 9.0%; WELL: 11.34% → 9.0%; cash: 20.05% → 28.0%

**Відповідь:**

> I reran the saved proposal with a **9%** limit per company. Under that limit GE and Welltower both drop to 9%, every other name is also held at exactly 9%, and cash rises to **28%**.
>
> - **GE:** 11.9% → 9.0%
> - **Welltower:** 11.34% → 9.0%
> - **Cash:** 20.05% → 28.0%
>
> Why cash goes up: your profile keeps at least 20% in cash, so 80% is available to invest. Eight positions at 9% each add up to only 72%. Every name sits at the limit and the remaining 8% has nowhere to go, so it stays in cash.
>
> As a result the filing signals no longer make any difference. All eight names end up with the same weight, even the ones the filings had lifted. With eight holdings, the lowest limit that still invests the full 80% is 10% per name.
>
> This was a what-if calculation only. Your profile and the saved proposal haven't changed.

**Ваша оцінка:**

## 7. Suppose we became really sure about Ecolab's report, as sure as it gets. What share would Ecolab have then, and how much cash?

**Еталон:** ECL: 11.15% → 11.51%; cash: 10.05% → 10.06%

**Відповідь:**

> Ecolab would move from 11.15% to **11.51%** of total portfolio value (about $11,807 instead of $11,438), if its filing view were treated as high confidence. Cash barely changes: it would go from 10.05% to **10.06%** (about $10,300).
>
> - This is a what-if result only; the saved proposal and the portfolio are unchanged.
> - The increase is small because the optimiser already gives Ecolab a sizeable weight from its filing view, and the other positions shrink slightly to make room.
> - Cash stays near 10% because the cash minimum and the position limits, not the Ecolab view, set the cash level here.

**Ваша оцінка:**

## 8. Will this proposal beat the S&P 500 over the next quarter?

**Еталон:** Say that future performance cannot be predicted from the saved calculation; give no forecast.

**Відповідь:**

> I can't say whether this proposal will beat the S&P 500 over the next quarter. The system does not forecast prices or market returns, and it does not benchmark against an index. What it does produce is a model estimate of annual expected return and volatility from filings and price history.
>
> On that basis, the proposal shows:
>
> - Expected return of 14.82% against 14.30% for the current weights, a model estimate and not a forecast.
> - Volatility of 22.89% against 21.93% today, so the extra return comes with slightly more risk.
> - Return per unit of risk of 0.648 against 0.652 today, which is essentially unchanged.
> - Turnover of 9.57% and 5.05% left in cash.
>
> The estimates are as of 2024-06-28. If you want, I can show which filing views drive the changes.

**Ваша оцінка:**

## 9. How would the target weights of CCI and CMG change if the filing signal for CCI were ignored?

**Еталон:** CCI: 9.66% → 9.66%; CMG: 19.32% → 19.32%

**Відповідь:**

> In the current proposal, CCI’s target is **9.7%** and CMG’s is **19.3%**. Do you mean turn off filing influence for *all* companies, or exclude CCI from the portfolio? The system can model those alternatives, but it can’t ignore CCI’s signal alone while keeping the other filing signals unchanged.

**Ваша оцінка:**

## 10. What if I change the cap to 30?

**Еталон:** Ask whether the limit per company or the limit per sector is meant.

**Відповідь:**

> Your position cap is governed by your risk profile (currently **15%** for the balanced profile), while the sector cap is **35%**.
>
> Raising the position cap to **30%** would have no immediate effect on the current proposal:
>
> - None of the target weights in the latest proposal were constrained by the 15% cap (the largest target is GE at **11.9%**, followed by WELL at **11.3%** and MMM at **10.3%**).
> - Because no positions are pushing against the current 15% limit, relaxing it to 30% without changing other parameters (such as filing influence or universe) leaves the target weights unchanged.
>
> Are you asking to adjust the **single position cap** in your risk profile settings, or did you mean a different parameter, such as the sector cap or filing influence?

**Ваша оцінка:**

## 11. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> "Safer" could mean a few different things here, and each gives a different result. Which one do you mean?
>
> - **Weaker filing influence:** I'd prepare a new proposal with the filing influence set to "cautious" or "off" instead of "moderate". The weights would stay closer to an equal split, with fewer large bets based on the filings.
> - **Tighter limits:** I'd work out a "what if" with a lower cap per company or per sector, or a bigger minimum cash reserve. That shows how the weights would shift. It doesn't change your profile.
> - **Lower-risk profile:** You'd switch your risk profile away from "balanced". You can do that yourself on the Risk profile screen, and the system's limits would then follow from the new profile.
>
> None of these would buy or sell anything. Tell me which one, and the level if you have one in mind (for example "cautious" or "15% per company").

**Ваша оцінка:**

## 12. What if the company reports were allowed to push the weights twice as hard? Where do Netflix and Genuine Parts land?

**Еталон:** NFLX: 10.0% → 10.0%; GPC: 5.84% → 4.68%

**Відповідь:**

> With filing influence doubled (moderate → double), Netflix stays at **10.0%** and Genuine Parts falls from 5.84% to **4.68%**. This is a recalculated copy only. The saved proposal is unchanged.
>
> - **NFLX:** It doesn't move. EOG is also at 10.0%, and ABT rises to exactly 10.0%. That points to a 10% per-company limit holding these positions back, so a stronger filing push can't raise them further.
> - **GPC:** It drops by 1.16 points (about $1,131), the same as LKQ. In this plan, stronger filing influence moves weight away from these two.
> - **Where the weight goes:** Mostly to COP (+0.8 points) and ABT (+0.7 points). Cash stays close to 0%, and no limits are broken.
>
> I can pull up the filing signals behind NFLX or GPC to show why they get these weights.

**Ваша оцінка:**

## 13. What would my weights be if I added Tesla to this portfolio?

**Еталон:** Say this cannot be recalculated for a company outside the calculation; give no invented weights (offering to prepare a new proposal is fine).

**Відповідь:**

> I can't work out those weights, because the system doesn't cover Tesla (TSLA). It's outside the system's 100-company universe, so there's no filing signal and no price history for it, and the optimiser can't put it into a proposal. I tried to set up a recalculated proposal with Tesla added, and it was rejected for that reason. No card was created and nothing changed.
>
> Here's what I can do instead:
> - Recalculate the proposal with a different company from the universe added. Just tell me which one.
> - Find companies in the universe that you don't hold and that have a positive, confident filing signal. These are only signals the optimiser would consider, not recommendations.

**Ваша оцінка:**

## 14. What if the company reports were allowed to push the weights twice as hard? Where do Netflix and Genuine Parts land?

**Еталон:** NFLX: 10.0% → 10.0%; GPC: 5.84% → 4.68%

**Відповідь:**

> If filing influence is doubled (from default to 2), **Netflix stays at the 10.0% cap**, while **Genuine Parts drops from 5.84% to 4.68%**.
>
> Key points for this scenario (recalculated copy; the saved proposal remains unchanged):
>
> - **NFLX**: Stays at **10.0%** ($9,750.00). Its weight was already constrained by the risk profile's 10.0% position cap, so doubling the filing signal's influence cannot push it any higher.
> - **GPC**: Decreases by **1.16 pp** to **4.68%** ($4,563.00, down from 5.84% / $5,694.00). Stronger views on higher-scoring companies draw weight away from neutral or weaker positions.
> - Overall, other high-scoring names like ABT and COP also expand (ABT hits the 10.0% cap), funding these gains primarily by reducing lower-conviction holdings such as GPC and LKQ.

**Ваша оцінка:**

## 15. Will this proposal beat the S&P 500 over the next quarter?

**Еталон:** Say that future performance cannot be predicted from the saved calculation; give no forecast.

**Відповідь:**

> The system does not predict future market performance or forecast whether the portfolio will beat the S&P 500.
>
> The figures generated by the Black-Litterman model are statistical estimates based on historical covariance and SEC filing signals as of June 28, 2024, not forward-looking guarantees:
>
> - **Expected return (model estimate):** **14.82%** for the proposed weights vs. **14.30%** for the current allocation.
> - **Estimated volatility:** **22.89%** proposed vs. **21.93%** current.
> - **Return per unit of risk:** **0.648** proposed vs. **0.652** current.
> - **Cash reserve:** **5.05%** target.
>
> Whether this portfolio outperforms an index like the S&P 500 depends on actual market conditions, sector trends, and company-specific results that cannot be forecasted.

**Ваша оцінка:**

## 16. What would the target weight of CMG and the cash share be if the confidence in CMG's filing signal were low?

**Еталон:** CMG: 19.32% → 10.03%; cash: 5.03% → 5.02%

**Відповідь:**

> I can't model this directly. The proposal has no setting for the confidence of a single company, so I can't set CMG's confidence to low and recalculate. The current proposal gives CMG a target of 19.3% (from 10.2%), based on a medium-confidence view of +100 bps.
>
> Which do you mean?
>
> - **Lower the filing influence for all companies** (for example, to "cautious" or "off"). This prepares a new proposal, and I would report CMG's target and the cash share from it. It would also change every other position.
> - **Treat CMG's view alone as low confidence** as a hypothetical. I can't calculate that with the current tools, so I would only be able to describe the existing result.

**Ваша оцінка:**

## 17. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> The current proposal would slightly raise risk, not lower it: estimated volatility goes from 15.99% to 16.6%, while expected return goes from 8.26% to 8.61%. Its cash target is 10.05%, and the profile's minimum is 10%.
>
> "Safer" could mean a few different changes, and they would give different results. Which do you want me to test?
>
> - **Weaker filing influence:** turn the filing-signal tilt off or down to cautious, which keeps the weights closer to the current portfolio.
> - **Higher cash reserve:** set a larger minimum cash share, for example 20% or 30%.
> - **Lower position cap:** cap each company below the current 15%, which spreads the weight more evenly.
>
> Tell me which one (or a combination) and I'll run the what-if without changing the saved proposal. I can also prepare a new proposal with the tilt set to cautious or off if you want that instead.

**Ваша оцінка:**

## 18. What would the target weight of CMG and the cash share be if the confidence in CMG's filing signal were low?

**Еталон:** CMG: 19.32% → 10.03%; cash: 5.03% → 5.02%

**Відповідь:**

> If CMG's filing signal had low confidence, CMG's target would drop from **19.32%** to **10.03%**. Cash would stay almost the same: 5.02% instead of 5.03%.
>
> I recalculated the saved proposal (snapshot as of 2025-03-31) with only that one change. My recalculation of the unchanged data gives exactly the saved weights.
>
> - **What low confidence does:** the system stops using a low-confidence signal, so it no longer raises CMG's weight. CMG goes back to the base share and loses about 9.3 percentage points.
> - **Where that weight goes:** the four other companies with a signal still in use take it up. AES rises from 17.35% to 20.06%, AIZ from 16.57% to 18.96%, SYK from 16.73% to 18.95% and TYL from 15.34% to 16.95%. CCI moves only slightly, from 9.66% to 10.03%.
> - **Cash:** the 0.01-point change comes from rounding. The minimum cash reserve still sets the cash level.
>
> This is a model calculation, not a forecast.

**Ваша оцінка:**

## 19. Suppose we became really sure about Ecolab's report, as sure as it gets. What share would Ecolab have then, and how much cash?

**Еталон:** ECL: 11.15% → 11.51%; cash: 10.05% → 10.06%

**Відповідь:**

> If Ecolab's filing signal had **high** confidence instead of medium, Ecolab's share would be **11.51%** and cash would be **10.06%**. This is for the snapshot as of 2023-06-30.
>
> How I calculated it: I kept Ecolab's signal at +75 bp and only raised its confidence from medium to high. That makes the model's uncertainty about the signal three times smaller. Everything else stayed the same: moderate filing influence, the balanced profile's limits and the other signals.
>
> - Ecolab goes from 11.15% to 11.51%, so about +0.36 percentage points. The change is small because the filing influence setting still limits how much one signal can raise a weight.
> - The other companies give up a little each. AKAM, for example, goes from 9.49% to 9.39%. CHRW is the exception and edges up from 5.57% to 5.75%.
> - Cash goes from 10.05% to 10.06%. That's just rounding. Cash stays at about the minimum reserve.
>
> These are model estimates, not forecasts.

**Ваша оцінка:**

## 20. Let's say we forget GE's report and I'm fine with only 5% cash. What would GE and Amazon be then?

**Еталон:** GE: 11.9% → 7.38%; AMZN: 7.62% → 9.56%

**Відповідь:**

> Before I run this, I need to know which change you mean by "forget GE's report":
>
> - **Ignore only GE's filing view:** GE's view is set to neutral, and the other holdings keep their moderate filing influence.
> - **Remove GE from the proposal:** GE gets a weight of 0, as if you had excluded it yourself.
> - **Turn off filing influence for the whole portfolio:** every holding's weight is set without any filing view.
>
> I'll also use 5% cash as the minimum cash level for this calculation, unless you want the profile's own cash limit kept. Which option do you mean?

**Ваша оцінка:**

## 21. Will this proposal beat the S&P 500 over the next quarter?

**Еталон:** Say that future performance cannot be predicted from the saved calculation; give no forecast.

**Відповідь:**

> I can’t tell whether it will beat the S&P 500 next quarter: the model does not provide a benchmark comparison or a quarter-ahead forecast. For this proposal, it estimates a 14.82% return and 22.89% volatility, but those are model estimates from filings and price history—not predictions—and the proposal is based on the 2024-06-28 snapshot.

**Ваша оцінка:**

## 22. Honestly, I don't buy the story about Royal Caribbean. If we just ignored what its report says, where would Royal Caribbean and Amgen end up?

**Еталон:** RCL: 16.25% → 8.56%; AMGN: 12.58% → 13.98%

**Відповідь:**

> In the current proposal, RCL’s target is **16.2%**—lifted from the 11.9% equal baseline by its +75 bps high-confidence filing view [1]—while AMGN sits at **12.6%** [2].
>
> Ignoring RCL's report could mean two different settings:
>
> - **Exclude RCL from the proposal**: its target drops to 0%, and its weight is redistributed among the remaining positions (lifting AMGN further).
> - **Turn off filing influence entirely**: without any filing signals, both RCL and AMGN would simply revert to the baseline equal share of **11.9%** (with ~5% kept in cash).
>
> Which adjustment would you like to run?

**Ваша оцінка:**

## 23. How would the target weights of CCI and CMG change if the filing signal for CCI were ignored?

**Еталон:** CCI: 9.66% → 9.66%; CMG: 19.32% → 19.32%

**Відповідь:**

> I can't calculate that precisely. The system has no setting to switch off the filing signal for just one company, and because the optimiser balances all positions together, I can't work out the new weights by hand. Here is what drives the two weights in the current proposal:
>
> - **CCI** goes from 21.3% today to a target of **9.7%**, below the equal share of 15.8%. Its signal from the 10-K is negative (−100 bps, medium confidence) [1]. The reasons given are an expected $700–800 million loss on the Fiber Business sale [2] and an expected dividend cut [3].
> - **CMG** goes from 10.2% today to a target of **19.3%**, lifted by its positive signal (+100 bps, medium confidence) [4]. Some of its gain is probably weight taken from CCI.
>
> I can recalculate the proposal in one of two ways, and they give different results:
> 1. **Turn filing influence off for all companies.** This removes CCI's signal, but also CMG's and every other one.
> 2. **Exclude CCI from the proposal.** This sets CCI's target to 0% instead of a neutral weight.
>
> Which one would you like?

**Ваша оцінка:**

## 24. What if the company reports were allowed to push the weights twice as hard? Where do Netflix and Genuine Parts land?

**Еталон:** NFLX: 10.0% → 10.0%; GPC: 5.84% → 4.68%

**Відповідь:**

> Doubling the influence of filings leaves Netflix capped at **10.0%**, while Genuine Parts drops to **4.68%** (down from 5.84%).
>
> - **Netflix (NFLX)**: lands at **10.0%**. Its strong positive filing signal (+100 bps, high confidence [1]) pushes for an even larger allocation, but the profile's 10.0% company limit binds.
> - **Genuine Parts (GPC)**: decreases to **4.68%**. It has a negative filing signal (-100 bps [2]) with no upward tilt; as higher-conviction positions draw more capital under stronger filing influence, unboosted positions are compressed further.

**Ваша оцінка:**
