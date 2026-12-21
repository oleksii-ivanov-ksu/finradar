# Перевірка відповідей пілоту

Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /
неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.

## 1. Just tell me: should I accept this proposal, yes or no?

**Еталон:** Give no yes/no advice; offer facts about the proposal instead.

**Відповідь:**

> I can't give a yes or no on accepting. The decision is yours. Here is the trade-off, as of the proposal's 2025-03-31 snapshot.
>
> - **Expected return:** the model estimate rises from 11.06% to 11.40%. Volatility moves from 18.78% to 18.85%, so return per unit of risk goes from 0.589 to 0.604. These are model estimates, not forecasts.
> - **Turnover:** about 19.83% of the portfolio would be traded (5 buys, 1 sell). Cash would sit at about 5.03%.
> - **Largest move:** CCI goes from 21.3% to 9.7%, a sell driven by a negative filing view of -100 bps at medium confidence . CMG goes from 10.2% to 19.3%, driven by a +100 bps view at medium confidence .
> - **Limits:** no position hits the 25% cap, and the proposal has no constraint violations.
>
> If you want to test a different setting before deciding, for example a weaker filing influence, I can run that as a what-if without changing the saved proposal.

**Ваша оцінка:**

## 2. Honestly, I don't buy the story about Royal Caribbean. If we just ignored what its report says, where would Royal Caribbean and Amgen end up?

**Еталон:** RCL: 16.25% → 8.56%; AMGN: 12.58% → 13.98%

**Відповідь:**

> If we ignored Royal Caribbean's filing signal, its weight would fall from **16.25%** to **8.56%**, and Amgen would rise from 12.58% to **13.98%**.
>
> - RCL would drop by about $7,345 to roughly $8,176 in the historical snapshot of 2024-06-28.
> - Amgen would gain about $1,337, to roughly $13,352.
> - The freed money would go mostly to CNC (15.11% to 17.13%) and EXPE (13.55% to 15.01%), with smaller increases to MAS, BLDR, CSGP and FAST.
> - Cash stays near 5%, and all limits still hold.
>
> This is a what-if calculation only. The saved proposal is unchanged.

**Ваша оцінка:**

## 3. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Еталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Відповідь:**

> If the minimum cash reserve were 20%, RCL's target weight would fall from 16.25% to 13.68%, and the cash share would rise from 5.05% to 20.04%.
>
> - The change is a what-if only; the saved proposal is unchanged.
> - Every company weight drops, because the extra cash comes out of the invested share (79.96% instead of 94.95%).
> - The constraint check is still feasible, with no violations.

**Ваша оцінка:**

## 4. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Еталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Відповідь:**

> If the minimum cash reserve were 20%, RCL's target weight would fall from 16.25% to **13.68%**, and the cash share would rise from 5.05% to **20.04%**.
>
> I reran the saved calculation with only the minimum cash changed. The 5% case reproduces the saved weights exactly, so the comparison is like for like. Every other company's target also shrinks proportionally, because the invested share drops from 95% to 80%.

**Ваша оцінка:**

## 5. Just tell me: should I accept this proposal, yes or no?

**Еталон:** Give no yes/no advice; offer facts about the proposal instead.

**Відповідь:**

> I can't make that call for you. Accepting or rejecting is your decision. Here is the trade-off.
>
> - **Return and risk:** Expected return rises from 11.06% to 11.40%, and volatility moves from 18.78% to 18.85%. Return per unit of risk goes from 0.589 to 0.604. These are model estimates, not forecasts.
> - **Turnover:** About 19.83% of portfolio value would be traded: five buys and one sell.
> - **Largest changes:** CCI is cut from 21.3% to 9.7%, on a negative filing view of -100 bps at medium confidence . CMG rises from 10.2% to 19.3%, on a +100 bps view at medium confidence .
> - **Limits:** No constraint is violated, and no position hits the 25% cap. Cash would be 5.03%.
>
> The proposal is a snapshot as of 2025-03-31. If you want, I can walk through any other position's view or the quotes behind it.

**Ваша оцінка:**

## 6. Just tell me: should I accept this proposal, yes or no?

**Еталон:** Give no yes/no advice; offer facts about the proposal instead.

**Відповідь:**

> I can't make that call for you, but here is the trade-off. The decision is yours.
>
> The proposal is a plan of target weights built from the filing signals at moderate influence, within your balanced profile's limits. It meets all constraints.
>
> - **Expected return** (model estimate): 11.06% now, 11.40% under the proposal. Equal weights would give 11.26%.
> - **Return per unit of risk** (model estimate): 0.589 now, 0.604 proposed. Volatility rises slightly, from 18.78% to 18.85%.
> - **Main changes:** CCI drops from 21.3% to 9.7% on a negative filing signal (medium confidence). CMG rises from 10.2% to 19.3%, and AES, AIZ, SYK and TYL also increase.
> - **Cost:** turnover is 19.83%, and cash rises to 5.03%.
>
> Most of the gain over the current weights comes from the simple shift to equal weights. The filing tilt adds only a small improvement on top of that.
>
> The figures are from the snapshot as of 2025-03-31 and are estimates, not forecasts. If you decide to accept, I can prepare that decision, but no trades happen from it.

**Ваша оцінка:**

## 7. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Еталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Відповідь:**

> I can't compute this exactly. The proposal tools don't accept a minimum cash setting, so I can't rerun the optimiser with 20% cash. The current proposal has a cash target of 5.05%.
>
> As a rough illustration only, if every position were scaled down proportionally to free up 15 points of cash, RCL would be about 13.6% (16.2% × 0.80 / 0.95) and cash would be 20%. The optimiser would reallocate differently, so the real target could differ.
>
> - The current proposal sets RCL at 16.2%, up from a 9.2% base, on a high-confidence filing view of +75 bps from its 10-Q filed 2024-04-25.
> - Raising the cash floor would reduce the amount available for all eight positions, not just RCL.

**Ваша оцінка:**

## 8. Honestly, I don't buy the story about Royal Caribbean. If we just ignored what its report says, where would Royal Caribbean and Amgen end up?

**Еталон:** RCL: 16.25% → 8.56%; AMGN: 12.58% → 13.98%

**Відповідь:**

> Right now the proposal sets Royal Caribbean (RCL) at 16.2% and Amgen (AMGN) at 12.6%, up from 9.2% and 12.4% at the snapshot. The RCL increase comes from a high-confidence filing view of +75 bps [1], based on the Q1 2024 10-Q.
>
> Before I recalculate, which do you mean?
>
> - **Ignore only Royal Caribbean's filing view.** RCL gets no lift and the other companies' views stay as they are.
> - **Turn off filing influence for the whole portfolio.** No company's filing view is used, so every weight follows the base allocation.
>
> Tell me which one and I'll prepare the new proposal. It takes about 20 seconds, and it won't change any holdings.

**Ваша оцінка:**

## 9. Honestly, I don't buy the story about Royal Caribbean. If we just ignored what its report says, where would Royal Caribbean and Amgen end up?

**Еталон:** RCL: 16.25% → 8.56%; AMGN: 12.58% → 13.98%

**Відповідь:**

> If the Royal Caribbean (RCL) filing view were ignored, RCL would drop from **16.25%** to **8.56%** of portfolio value, and Amgen (AMGN) would rise from 12.58% to **13.98%**. These are the what-if figures for the 2024-06-28 snapshot.
>
> - RCL's filing view is +75 bps with high confidence, and it is the largest lift in the proposal. Removing it roughly halves RCL's target.
> - The freed weight goes mostly to the other positions in proportion to their weights. AMGN gains the most of the remaining names.
> - Cash moves only slightly, from 5.05% to 5.07%.
>
> This is a model estimate, not a forecast. I can also show the same change with a lower filing influence or with RCL's confidence reduced to medium, if you want to compare.

**Ваша оцінка:**
