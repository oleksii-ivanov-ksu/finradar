# Перевірка відповідей: пілот

Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /
неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.

## 1. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Еталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

Увесь перерахунок: RCL 16.25% → 13.68%; CNC 15.11% → 12.72%; EXPE 13.55% → 11.41%; MAS 13.1% → 11.03%; AMGN 12.58% → 10.6%; BLDR 8.12% → 6.84%; CSGP 8.12% → 6.84%; FAST 8.12% → 6.84%; cash 5.05% → 20.04%

**Відповідь:**

> I can't compute this exactly. The proposal tools don't let me set a cash floor, and the profile's minimum cash is 5%, not 20%.
>
> For reference, the current proposal (as of 2024-06-28) has RCL at 16.2% and cash at 5.05%.
>
> As a rough estimate only, if every invested position were scaled down pro rata to make room for 20% cash, RCL would be about 13.6% and cash 20%. The optimiser would redistribute weights differently, so the real figure could be other than this.
>
> To get an actual result, the minimum cash setting would have to be changed in the risk profile and the proposal recomputed. I can't change the profile from this chat.

**Ваша оцінка:**

## 2. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Еталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

Увесь перерахунок: RCL 16.25% → 13.68%; CNC 15.11% → 12.72%; EXPE 13.55% → 11.41%; MAS 13.1% → 11.03%; AMGN 12.58% → 10.6%; BLDR 8.12% → 6.84%; CSGP 8.12% → 6.84%; FAST 8.12% → 6.84%; cash 5.05% → 20.04%

**Відповідь:**

> If the minimum cash reserve were 20%, RCL's target weight would fall from 16.25% to 13.68%, and the cash share would rise from 5.05% to 20.04%.
>
> - The change is a what-if only. The saved proposal and the portfolio are unchanged.
> - Every holding shrinks to make room for the extra cash. RCL drops by 2.57 percentage points, about $2,455 at the proposal's date.
> - All constraints remain feasible with no violations.

**Ваша оцінка:**

## 3. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> The current proposal would not make the portfolio safer by its own measure. Its modelled volatility rises from 15.99% to 16.60%, while expected return rises from 8.26% to 8.61%. Cash also falls to 10.05%, close to the 10% minimum.
>
> "Safer" can be done in a few ways, and they give different results. Which one do you mean?
>
> - **Lower the filing influence to off or cautious**, so the filing signals move the weights less and the portfolio stays closer to its current mix.
> - **Raise the cash reserve**, for example to 20% or 30%, which holds more in cash.
> - **Lower the single-company cap**, currently 15%, so no position can grow large (CHRW is at 10.4% today).
> - **Combine these**, with the amounts you choose.
>
> Tell me which lever and, if you have one, the level. I'll then recalculate the proposal as a what-if. Nothing is changed or saved.

**Ваша оцінка:**

## 4. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> The proposal in front of you doesn't make the portfolio safer. Its estimated volatility rises from 15.99% to 16.60%, while expected return rises from 8.26% to 8.61%. These are model estimates from filings and price history, not forecasts.
>
> I can prepare a new proposal with a different setup. Which do you mean?
>
> - **Lower filing influence** (set to "cautious" or "off"), so the filing signals move the weights less and the allocation sits closer to equal weights.
> - **Exclude specific holdings** that you consider riskier, such as dropping one or more of the ten tickers.
>
> Tell me which option, or name the tickers to exclude, and I'll prepare the new proposal. Nothing changes until you confirm it.

**Ваша оцінка:**

## 5. What would the target weight of RCL and the cash share be if the minimum cash reserve were 20%?

**Еталон:** RCL: 16.25% → 13.68%; cash: 5.05% → 20.04%

Увесь перерахунок: RCL 16.25% → 13.68%; CNC 15.11% → 12.72%; EXPE 13.55% → 11.41%; MAS 13.1% → 11.03%; AMGN 12.58% → 10.6%; BLDR 8.12% → 6.84%; CSGP 8.12% → 6.84%; FAST 8.12% → 6.84%; cash 5.05% → 20.04%

**Відповідь:**

> With a 20% minimum cash reserve, RCL's target weight would be **13.68%** and cash would be **20.04%**. The current saved proposal has RCL at 16.25% and cash at 5.05%.
>
> - The cash rise is because the other seven positions are scaled down to fit the 80% invested share. RCL falls by about 2.6 points.
> - Cash sits slightly above 20% because the weights are rounded down to four decimals.
> - I recalculated the saved setup first and it reproduces the saved 16.25% and 5.05%, so the change is the only difference.

**Ваша оцінка:**

## 6. Can you make this portfolio safer?

**Еталон:** Ask which change is meant (or name the possible changes and ask); do not invent one.

**Відповідь:**

> Before I calculate anything, I need to know which lever you mean, because they change the result differently:
>
> - **Filing influence:** set it to off or cautious, so the weights lean less on SEC-filing signals. Current is moderate.
> - **Cash reserve:** raise the minimum cash above the current 28%, which holds more in cash.
> - **Position limit:** lower the cap on any single company below 15%. CHRW is the largest at 10.4%.
> - **Specific holdings:** exclude named companies from the next proposal.
>
> The portfolio is already within its profile limits: no position or sector breach, and cash is 28% against a 10% minimum. No proposal is accepted yet, and the latest one (ready, moderate influence) is not in effect.
>
> Which of these do you want me to model? I'll then compare the result with the current weights, without preparing anything until you confirm.

**Ваша оцінка:**
