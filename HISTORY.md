# Research log

One entry per commit, mistakes included.

## 1. Pre-registration (config.yaml, targets and the proposal)

Wrote docs/proposal.md, config.yaml and paper/targets.json before downloading any option data. Table 1 of Malz
(2014) was transcribed into targets.json by a script that reads the extracted PDF text, so no cell was typed by
hand.

Planned this project around Breeden and Litzenberger (1978), but I cannot get that paper without JSTOR, and it is a
theorem rather than a set of numbers to match. Malz (2014) is free, states the theorem (his eqs. 1 to 3), and prints
inputs and outputs I can check, so it is the paper replicated here.

Reading the paper closely: Table 1's second block is dated 04Apr2014, but its footnote gives inputs for 21Dec2012,
which is also the date of the p.13 smile, and the 04Apr2014 vols differ from that smile. So no rates are printed for
the second block; config.yaml says how I infer them. The footnote forwards imply tenors of about 0.245 and 0.247
years, not exactly 0.25, so I use 0.25 as registered and report the implied value too.
