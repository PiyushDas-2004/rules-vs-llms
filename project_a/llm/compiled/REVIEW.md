# Review of the LLM-compiled rules

`raw/` holds the two modules exactly as `gemini-helium` wrote them, one call each. The files next to
this one are the corrected versions. The advisor itself runs on the hand-written rules.

## What the automatic comparison showed

- As written, both modules matched all 232 official answers, with every rupee under the right clause.
- On 20,000 random people they differed from the hand-written rules by Rs 1 or 2 in about one case in nine.
- Every difference came from the HRA exemption. The department's HRA calculator drops its paise. The rule
  text given to the model did not say so, so the model kept them. The fault was in the text, not in the model.

## What was changed

One line in each module: the HRA exemption is now a whole-rupee figure. After that there is no difference
on the 20,000 random people. `python -m project_a.measure` repeats the comparison.

## Reviewed by a person

**Still open.** The comparison above was automatic, and Claude made the one-line correction. Nobody has yet
read both modules line by line against `llm/law/*.md`. Until a name and date stand here, the compiled
modules serve only as a check on the hand-written rules.
