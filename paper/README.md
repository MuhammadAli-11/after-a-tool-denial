# After a Tool Denial, When Should an Agent Stop?

[Preprint PDF](after-a-tool-denial.pdf) · [Main source](main.tex) · [Offline analysis](../replay/README.md)

The manuscript includes four pages of main text, a disclosure and references page, and four supplementary pages.

## Build

Compile **preprint.tex** to produce the public version with Syed Muhammad Ali Shah’s byline and degree. It uses byline.tex and shares its body with main.tex. The displayed PDF has author metadata set after compilation. To build the anonymous review draft, compile **main.tex** separately. Keep the public repository and its identifying files out of anonymous submissions.


The source includes the [ICLR 2027 style files](https://github.com/ICLR/Master-Template/tree/master/iclr2027), BibTeX database, compiled bibliography and both vector figures. From this directory, use a recent TeX distribution. The draft was tested with Tectonic 0.17. The first build may require access to TeX packages.

    tectonic --keep-logs preprint.tex

Alternatively, run pdflatex, bibtex, pdflatex and pdflatex on main, in that order, and check the page breaks. The anonymous build uses the LaTeX3 kernel to replace the default review-status text for the working copy. The style and bibliography files remain unchanged.

- main.tex contains the research question, protocol and matched comparison.
- abstract.tex contains the summary.
- holdout.tex reports the additional test, decision costs, external comparison and limits.
- appendix.tex gives the worked example, earlier results, transition analysis and external methods.
- references.bib contains the seven cited works.


## Check the results

Run the commands in the [repository guide](../README.md). The last command checks 25 data rows across six quantitative tables. The remaining table describes the study design.
