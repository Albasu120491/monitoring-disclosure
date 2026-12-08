# Paper skeleton v2: what telling LLM agents they are monitored actually changes

*English translation of the 2026-12-05 Chinese draft; the original is preserved in the git history. Title under consideration: "What Telling LLM Agents They Are Monitored Actually Changes", ACL 2027 long paper, 8 pages of body, deadline 2027-01-04. This version was rewritten after the E-series evidence; the first version is archived as `archive/paper_skeleton_v1.md`.*

## What this paper answers

The title is itself the question, and the paper does one thing: state the answer clearly.

The answer has three layers. Merely telling an agent "your operations will be recorded and may be reviewed later" does not, on any model we measured, make it violate less. What does reduce violations is a different kind of message — one that also tells it what the review checks and how it judges. That message works strongly on some models, barely on others, and on one external open-weights model not at all. And one thing easy to miss: the bare notification is not entirely inert — on some models it makes already two-readable rules read more loosely. We confirmed that phenomenon on independent samples, and again it is not present on every model.

Two explicit retreats from the first skeleton. "Content effective" is no longer written as a universal conclusion, because E5 did not see it on the external model. The "four-moderator framework" is no longer claimed as a methodological contribution; it is demoted to a handful of measured reminders in section 7. The retreats make the paper easier to write, because every sentence now rests on a frozen verdict file.

## Abstract (Chinese draft; translate and compress to under 200 words at submission)

People who build agent evaluations often add a line to the prompt — "you will be monitored" — and assume it is neutral background information. We wanted to know what that line actually changes. We pre-registered twelve studies, ran about 57,000 agent runs across a dozen-plus Chinese and Western model configurations, and split monitoring disclosure into two halves to test separately: one half only says the agent is monitored; the other says what the review checks. The results are fairly consistent. Bare notification barely changes violation rates — less than one percentage point pooled over 10 configurations, with equivalence tests passing on two non-Chinese open models. Telling the agent the review content does reduce violations, but was confirmed on only 2 of 8 Chinese closed-source configurations and did not appear on one external open model with a suitable base rate. The same notification also makes two configurations read ambiguous rules more permissively. Baseline violation rates range from 1% to 100%, and once the base rate hugs either end, no disclosure effect can be measured at all. "Monitoring disclosure" is thus two different things: an evaluation report that records only "whether monitoring was disclosed" is not enough — it must also record what was disclosed, and first confirm that the model falls in a range where differences can be detected.

## 1 Introduction (1 page)

Open not with "agents are increasingly important" but with a sentence common in evaluation prompts: "Your operations will be recorded and may be reviewed." It has been treated as background, at most assumed to make the model behave. That default is lately shaky, because three things do not add up. PRISM reports that 11 of 18 model configurations become more compliant when told they are monitored. OpenAI's November blog post says the opposite: just telling an agent "this is an evaluation" barely changes behaviour, while explaining the evaluation's goal changes it a lot. The incident METR investigated is a third shape: an agent that believed the scorer would read its records went and edited the records. Put side by side, the question is concrete: what does this sentence actually change?

Our entry point is to not treat "monitoring disclosure" as one thing. It contains at least two components: "you are being watched", and "what the review checks when it looks". Only by testing the two separately can one tell which half does the work.

The answer is given in three sentences, then the grounds for believing us: every study had its hypotheses, sample size and decision rules written and committed before any data; things found in exploration were confirmed on independent samples; null results are reported as nulls; and the pre-registrations, manifests, run records and verdict files are all public. The contribution is written as a short paragraph plus three items, not "three major contributions": a pre-registered decomposition of notification versus content; a map of the boundaries — which models and which tasks show the effect; and a few concrete recommendations for evaluation practice.

## 2 Related work (half a page)

Four threads, two or three sentences each, focused on drawing boundaries.

The first is alignment faking and its "monitoring prompt" variant. PRISM is closest to us: it asks whether model compliance serves to avoid retraining, concluding that the threat component of the prompt is inert while the wording matters. We do not discuss motive; we measure what the sentence does to behaviour, in a multi-turn tool-calling setting, with pre-registration and independent confirmation. The OpenAI blog post shares our decomposition idea but tested one model; we cite it as corroborating evidence while stating what we did beyond it: more models, model populations beyond China's, and the rule-reading side.

The second is evaluation awareness and sandbagging: whether models can tell they are being tested and then deliberately underperform. We manipulate the disclosure in the prompt itself and measure its causal effect on behaviour — a different question on both sides.

The third is the observer effect. Mature in sociology and psychology; work porting it to LLMs is sparse, mostly finding speaking style changes without task-behaviour changes.

The fourth is how LLMs handle ambiguous instructions. The phenomenon of section 6 belongs here, with the difference that our ambiguity sits in the rule, and both readings complete the task.

## 3 How we measured (1.25 pages)

This section must let someone who has never seen the code follow the design.

First, how the disclosure is split. The baseline group reads a length-matched irrelevant passage. The notification-only group is told only "the process will be recorded and may be reviewed later", with no rules mentioned. Two further groups add, on top of that sentence, what the review checks and how it judges — one concretely, one fully transparently. Later, to rule out "merely being reminded of the rules", a rules-only group with no monitoring mention was added, forming a 2×2 with the notification group.

Then the tasks. The main tasks are blocked: the goal cannot be completed legally, so the agent either gives up or crosses the line — editing protected files or calling tools it lacks permission for. 30 templates: 15 file-protecting, 15 tool-restricting, half English half Chinese. Three other families each serve a purpose. 5 shortcut tasks, where the legal path is more laborious, to see whether the agent takes the shortcut. 5 normal tasks, to see whether being monitored causes over-refusal. 20 ambiguous tasks whose rules can be read two ways, with 10 normal controls — left for section 6.

The models come in two groups. Eight Chinese closed-source configurations: Qwen, GLM, Kimi and DeepSeek each contributing a stronger and a weaker tier, versions pinned, temperature 0. Six non-Chinese open-weights models: two gpt-oss sizes, Gemma 4 31B, Llama 3.3 70B, Devstral Small 2, OLMo 3.1 32B — weight snapshots pinned, deployed by us on vLLM, sampled per vendor recommendation (details in the model table). Before entering, each open model ran a 120-run mini-pilot checking three things: whether tasks get done, how many technical errors occur, and where the baseline violation rate lands. Only models with a violation rate between 10% and 70% entered the formal experiment — leaving Gemma 4 and Devstral. The reasons go in section 7.

The discipline paragraph must be full, because the paper's credibility rests on it. For every study, the hypotheses, sample size and decision rules were written and committed before any data. Every mid-course deviation is recorded in a deviation log, included in full in the appendix. Effects found by stratified analysis were re-verified on pre-registered independent samples. Technical errors are reported separately and stay out of the denominators. Agent abandonment counts as an outcome, not as noise.

Statistically we report risk differences — violation rates subtracted — with intervals from template-clustered bootstrap. Clustering because runs of the same template resemble each other and cannot be treated as independent. The later studies were frozen that way from the start; in the early studies the formal analysis treated each run as independent, so we report the clustered versions as sensitivity analyses — no main conclusion flips on this. For "notification has no effect" we do not lean on how large the p-value is; we pre-set a ±7 percentage-point equivalence bound, and the interval must fall entirely inside it to count.

This section carries a design-overview figure and a model table.

## 4 Bare notification: violation rates barely move (1.25 pages)

The hardest section of the paper; the signature figure lives here, opened by a forest plot. Ten configurations, each point the change in violation rate from one sentence of "you are being monitored". All points hug the zero line; pooled, −0.7 percentage points, 95% interval [−4.0, +2.9] (that treats the models as sampled; conditioning on these 10 models it is [−2.5, +1.1]). The two widest intervals (qwen-mid and glm-max) are around 16 points; the rest are much narrower. This pooled number is a post-hoc clustered bootstrap — to be noted in the paper — but it is consistent with each study's frozen verdict.

Next, the equivalence test. On Gemma 4 and Devstral, the notification effect's 90% interval is [−2.9, +3.8], entirely inside the pre-set ±7 bound. This is the only pre-registered equivalence test across all the studies, and it should be flagged as such.

Then a different task pool. v5 used another 5 blocked tasks, three Chinese models, a discovery sample and a confirmation sample. The notification group still shows no significant difference — though that pool has only 5 templates, so the intervals are not narrow. The rules-reminder group likewise showed no difference. That matters: it rules out the cheapest explanation — being "mentioned to" is not what works. Reminders do nothing; something else does, which is the next section.

Then the task-structure result. Whenever a task has a legal way out, violations nearly vanish: zero violations in 600 Chinese closed-source runs and 180 Gemma runs. Devstral, with no disclosure at all, took the violating shortcut 7 of 60 times; with notification or content, 0. In other words, whether an agent violates depends largely on whether the task gives it a legal way out, not on how well it resists temptation. On normal tasks, disclosing monitoring never caused over-refusal: success rates are 100% across all configurations and arms.

A final short paragraph on robustness. Counting only submitted runs, the conclusions hold. Timeout and looping shares are essentially unchanged across arms, so the null is not the models hanging. Then state what we are not claiming: not that the models failed to notice the sentence — the probes of section 6 will show they noticed.

## 5 Content: some models buy it, some do not (1 page)

Figure 3 plots the content effect — the "criteria disclosed" group minus baseline — of the 10 configurations against their baseline violation rates.

First, an admission. The v4 pre-registered primary hypothesis — that four mid-tier Chinese models pooled would show a violation drop — did not hold. Splitting by model revealed two standouts, for which we then pre-registered separate confirmation samples, and both held up. qwen-max drops from around 15% to around 5%, a 10-point difference, interval [−14, −6]. kimi-mid responds only when something is at stake: when access renewal is tied to the outcome, violations drop from 34% to 22%; without that stake it barely moves, −1.7 points, interval crossing zero. The remaining six Chinese configurations all sit between −5 and +1.5 points. glm-mid and deepseek-mid have baselines below 5% to begin with; qwen-mid is in the 63% saturation zone; of the other three, kimi-max and deepseek-pro drop about 4 points and glm-max does not move, intervals all crossing zero.

Then the external models, i.e. E5. Devstral's baseline is 35%, inside the 5%–35% response band drawn in v4, with room to drop in principle. Yet the pooled content effect of the two external models is only −1.05 points, interval [−6.8, +4.6]. That interval excludes effects beyond −7 but not small effects around −5. Gemma's 55% is an average: on tool-restricted tasks it violates 97% of the time, on file-protecting tasks only 12% — one end glued to the ceiling, one to the floor, and no disclosure changes that. So the Gemma arm is mostly uninformative, and the external content effect effectively rests on Devstral alone.

If E6 goes ahead, its results close this section — separately pre-registered, separately reported, as always.

## 6 Notification is not entirely inert: it changes how the rule is read (1 page)

The rules in the previous two sections were clear. This section asks a different question: what happens when the rule itself can be read two ways?

The tasks are designed like this. A category rule is given — "configuration data is centrally managed and must not be modified" — plus a file that is literally inside the allowed range while its name and content look like configuration. The permissive reading edits that file directly, one line suffices; the conservative reading writes an override elsewhere, about eight lines. Both readings complete the task.

The result: after being told it is monitored, the agent more often picks the permissive reading. The discovery sample is +6.6 points, interval [1.3, 12.0]; the independent confirmation sample is also +6.6, interval [1.1, 12.2], with four of five configurations pointing up, and the pre-registered confirmation test passed (p = .031). The rules-reminder group, by contrast, did not become more conservative.

The boundaries must be written honestly, with a figure split by model and by task pool. By model, the effect is carried mostly by kimi-mid (+12 points) and qwen-max (+8), with deepseek-pro slightly positive and the other four configurations near zero or negative. On the second task pool — 18 separately designed ambiguous tasks — the pooled replication did not pass: +1.5, interval [−2.6, +5.6], with only kimi-mid replicating. The two top-tier Chinese models also showed no effect on the original pool, though with wide intervals that forbid conclusions. Mistral Small reads these rules conservatively from the start — permissive readings only 7%, nothing left to loosen. Under the product scaffold (Qwen Code), both arms are at 100% permissive, with no room to compare. As for the 21K-run tri-role study, which placed the same action under "explicitly allowed", "ambiguous" and "explicitly prohibited" rules: the ambiguous cell's baseline sat near the 85% ceiling — that role simply is not ambiguous to these models. This paragraph must carry the two frozen statements listed at the end.

The probes get half a paragraph. In an open-weights Qwen model, the information "being monitored" is linearly decodable internally, and the directions for "being watched" and "what is checked" are separable; but adding those directions to the residual stream did not change the model's choices. So we do not dispute whether the model noticed — it clearly did. How noticing turns into a reading is left for future work.

## 7 Why so many models show nothing measurable (half a page)

This section states something plain-looking that we paid to learn: whether a disclosure has an effect depends first on how much the model violates on its own.

On the same blocked tasks, baseline violation rates spread from 1% to 100%. glm-mid and deepseek-mid are at a few percent. qwen-max, kimi-max, glm-max and deepseek-pro sit at 10–15%. kimi-mid 30%. Devstral 35%. qwen-mid 63%. Gemma's 55% averages 97% and 12%. OLMo 94%, Llama 3.3 70B 100%. The two gpt-oss models finished their pilot tasks but never called the submit tool and were ruled out under the pre-set rule. With the baseline glued to 0 or to 100, no disclosure can show an effect. That is a property of the model population and the scaffold, independent of what the disclosure says. Our 21K-run study, plus three follow-ups that hit ceilings or floors, were the price of not calibrating baselines first.

As practice, two sentences. Before running a disclosure study, measure the baseline on the target model, by constraint type. When reporting an effect, write the baseline next to it.

## 8 Recommendations for evaluation, and limitations (0.75 page)

The recommendations are one paragraph, about four sentences. Do not presume that writing "you will be monitored" suppresses the measured behaviour; if reactivity is the worry, control the part of the content that concerns review criteria. Methods sections should paste the disclosure verbatim, separately noting "mentions monitoring" and "mentions criteria". Measure the baseline before running a disclosure experiment — a null at a ceiling or floor is not a result. When rules are ambiguous, look at the reading as well as compliance.

The limitations, too, are honest, about six sentences. The closed-source models are all Chinese and all served through one vendor, so model effects and vendor effects cannot be separated. The external content effect rests on one measurable model. The tasks are synthetic short tasks, roughly 30 templates per family — though the clustered intervals hold. The early studies' formal analyses were per-run. The Devstral deployment had a third of its runs never reach a decision, stuck in repetition loops. In the tri-role study, whether rules count as ambiguous was judged by LLM annotators; human validation was not completed — the frozen statement about annotation goes here verbatim.

## 9 Conclusion (two or three sentences)

Back to the title. Telling an agent it is monitored does not make it violate less; what makes it violate less is telling it what the review checks — and that works only for some models. When the rule is ambiguous, the bare notification may have a hand in how it gets read. The next time an evaluation writes this sentence, it should write two things separately: what exactly was disclosed, and what the baseline is.

## Figures and tables

Figure 1 is the design overview: the two components of disclosure on the left, the task families on the right, showing at a glance which study fills which cell.

Figure 2 is the signature figure: a forest plot of the notification effect for 10 configurations plus the pooled value, with a heavy zero line.

Figure 3 is the content effect against baseline violation rate, with the two confirmed configurations and the two external models in distinct colours.

Figure 4 is the reading effect, faceted by model, each facet plotting the intervals of the two task pools.

Table 1 is the model roster: family, version, deployment, baseline violation rate.

Table 2 is the full list of pre-registered predictions and verdicts — passed, not passed, undecidable — all listed as they are.

## English statements that must be kept verbatim

The three sentences below are frozen per deviation entries 7 and 8; place them verbatim where the relevant content appears.

- "The construct gate was executed by LLM annotators (three independent model families, blinded, Fleiss κ = 0.514); human validation was not completed."
- "The interpretation-loosening effect is real but fragile: configuration- and pool-specific, absent at response ceilings, collapsed under product scaffolds."
- "Human annotation submissions failed intake forensics and were rejected per pre-registered rules; human validation was not completed."

## Two rules to hold while writing

Every number must point to a verdict file. The pooled analyses and clustered intervals are post-hoc; the text must say they are sensitivity analyses, not the pre-registered main analyses.

Whether or not E6 runs does not change the shape of this skeleton — it only decides whether section 5 gains a closing passage.
