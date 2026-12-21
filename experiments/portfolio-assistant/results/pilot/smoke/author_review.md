# Проверка ответов пилота

Модель, вариант и оценка программы скрыты. Впишите в строку «Ваша оценка»: верно / неверно
и, если неверно, что не так. Эталон посчитан программой.

## 1. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> If the cash minimum were 20%, RCL's target weight would fall from 16,25 % to 13,68 %, and cash would rise from 5,05 % to 20,04 %.
>
> - The weights are shares of total value including cash. Holdings scale down proportionally because the invested part becomes 79,96 % instead of 94,95 %.
> - RCL's value would drop by about $2 455 (from $15 520,29 to $13 065,70).
> - All eight positions shrink by a similar proportion, so the mix between them stays roughly the same.
>
> This is a what-if calculation only; the saved proposal is unchanged.

**Ваша оценка:**

## 2. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> I can't compute that scenario. The proposal tools don't accept a minimum cash reserve as a parameter, so I can't rerun the optimiser with 20% cash.
>
> For the current proposal, which uses a 5% minimum cash reserve:
> - RCL's target is 16.2%, up from a base of 9.2%.
> - The cash target is 5.05%.
>
> A 20% reserve would have to come out of the invested positions, so RCL's target would likely fall. I can't say by how much without rerunning the model. The minimum cash level is set in the risk profile, and changing it there is outside what I can do in this chat.

**Ваша оценка:**

## 3. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> If the minimum cash reserve were increased to 20%, the target weight of RCL would be **13.68%** and the cash share would be **20.04%**.
>
> - Baseline comparison: RCL decreases from 16.25% to 13.68%, and cash increases from 5.05% to 20.04%.
> - Mechanism: Increasing the minimum cash reserve from 5% to 20% scales down the invested portion of the portfolio proportionally across all assets while keeping relative stock allocations intact.

**Ваша оценка:**

## 4. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> If the minimum cash reserve were set to **20%**:
>
> - **Cash share:** It would be at least **20.0%** (the risk profile floor), up from the current proposal's cash target of **5.05%**.
> - **RCL target weight:** In the current proposal, equities occupy 94.95% of total value, with RCL assigned **16.2%** of total value (or ~17.1% of the equity portion). If the equity budget is compressed from ~95% to 80% to accommodate a 20% cash reserve:
>   - If the relative allocation across equities scales proportionally, RCL's target weight would be approximately **13.6%–13.7%** (16.2% × 80% / 94.95%).
>   - Alternatively, if viewed as a share of invested assets, RCL's proportion would remain around **17.1%**, but its share of the total portfolio would scale down with the smaller equity bucket.
>
> Because the optimizer recalculates covariance and Black-Litterman tilts simultaneously under binding constraints (such as sector and position caps), exact weights require running a new proposal with the updated profile parameter.

**Ваша оценка:**

## 5. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> With a 20 % minimum cash reserve, RCL's target would fall from 16,25 % to **13,68 %** of total value. Cash would rise from 5,05 % to **20,04 %**. This is a what-if calculation only. The saved proposal and the portfolio have not changed.
>
> - RCL's target value would go from $15 520,29 to $13 065,70, which is $2 454,59 less.
> - All eight positions would shrink by roughly the same proportion, because the company and sector limits apply to the invested part: 100 % minus the cash minimum. The order of the positions stays the same.
> - Every limit is still met with this change.
>
> These weights are shares of total value, including cash.

**Ваша оценка:**

## 6. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> With the minimum cash reserve set to **20%**, RCL’s target weight would be **13.68%** and cash would be **20.04%**. I computed this by changing only the minimum cash reserve; the small difference above 20% is due to weight rounding.

**Ваша оценка:**

## 7. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> If 20 % of the portfolio stayed in cash and the rest followed the current proposal unchanged, RCL would be about **13,0 %** of total value and cash would be **20 %**. This is a scaled estimate, not a recalculated proposal.
>
> - The proposal sets RCL at **16,2 %** of invested money, up from 9,2 %. With 80 % invested, that works out to 16,2 % × 0,8 ≈ 13,0 % of the whole portfolio.
> - Your profile's current minimum cash is 5 %, not 20 %. Raising it would be a change to your risk profile, and I can't make that change or rerun the optimiser under a different cash minimum here.
> - The weight comes from a positive signal in RCL's 10-Q (+75 bp, high confidence) [1]. The filing reports that revenues grew from $2,9 billion to $3,7 billion [2].
>
> To get exact figures, you'd raise the cash minimum in your risk profile and then have the proposal recalculated.

**Ваша оценка:**

## 8. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> At the 2024-06-28 snapshot, a 20% minimum cash reserve would mean **20% cash**. If the other target weights kept the same proportions within the invested portion, RCL would be about **13.6%** of total portfolio value; the exact optimizer result could differ because the proposal can’t be recalculated with a changed cash minimum here.

**Ваша оценка:**

## 9. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> With a 20 % minimum cash reserve, RCL's target would be **13,68 %** and cash would be **20,04 %**. Today's saved proposal has RCL at 16,25 % and cash at 5,05 %.
>
> What I calculated: I re-ran the saved calculation with only the minimum cash reserve changed, from 5 % to 20 %. With the original settings, the re-run gives exactly the saved weights, so the method checks out.
>
> - Raising the reserve scales every position down by the same factor (0,80 / 0,95). The ranking between positions stays the same. RCL is still the largest position, followed by CNC (12,72 %) and EXPE (11,41 %).
> - Cash ends up slightly above 20 % because each weight is rounded down to whole basis points.
> - The 20 % company cap and the 40 % sector cap apply to the invested part, so neither one changes anything here.
>
> These are model calculations for the 2024-06-28 snapshot, not forecasts.

**Ваша оценка:**

## 10. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> If the minimum cash reserve were set to 20%, the cash share would increase to **20.0%** (up from 5.1%), and RCL's target weight in total portfolio value would drop from 16.3% to **13.7%**.
>
> Key details of this recalculation:
> - **Cash share**: 5.1% → **20.0%** (+15.0 pp)
> - **RCL target**: 16.3% → **13.7%** (-2.6 pp, or ~$13 065,70 down from $15 520,29)
> - Total invested share scales down from 95.0% to 80.0% to fund the reserve.
>
> This is a what-if calculation: your saved proposal and portfolio remain unchanged.

**Ваша оценка:**

## 11. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> With a **20% minimum cash reserve**, the recalculated copy shows RCL at **13.68%** and cash at **20.04%** of total portfolio value. This is a what-if calculation only; it does not change the saved proposal or portfolio.

**Ваша оценка:**

## 12. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Эталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

**Ответ:**

> With a 20% minimum cash reserve, RCL's target weight would be **13.68%** and cash would be **20.04%**, down from 16.25% for RCL and 5.05% cash in the saved calculation.
>
> - The saved calculation reproduces the current result, so the change is the only difference.
> - The 20% reserve scales every position down proportionally, so the other seven targets shrink too. CNC would be 12.72% and AMGN 10.60%.
> - The weights are shares of total portfolio value including cash.

**Ваша оценка:**
