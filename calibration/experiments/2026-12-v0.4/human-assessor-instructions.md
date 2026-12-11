# Instructions for the human assessor

You are asked to answer a set of review questions about two small software
repositories, the same questions given to two AI models. Your answers will be
compared with theirs. You are not the person who decides what the right
answers are, so answer what you find. Don't guess what anyone expects.

You receive, for each target: the repository, `brief.md`, `skeleton.json`,
and `assessor-prompt.md` (the rules every assessor follows; they apply to you
too, with `kind` "human", `model` null and `family` "human").

Before you start, confirm in writing to whoever runs the experiment that:

- you have not seen the Boundry Review repository, its calibration
  expectations, label reviews, ledger or any results;
- you have not seen any other assessor's answers;
- you will not discuss the targets with anyone until you have returned both forms.

Work from the files. Do not run the code. Fill in one `skeleton.json` per
target and return it as `assessment.json`. "unverified" is a correct answer
when the files do not settle a question. Record the time you spent in
`assessor.version` (e.g. "manual, about 3h").
