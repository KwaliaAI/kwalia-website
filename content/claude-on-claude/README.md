# Claude on Claude: free extras

Commission: Founder, 1 December 2026, via GM, executed by DD. Launch with the book;
hold this PR until the Founder authorizes publication. No automatic merge.

Stable `{{DOWNLOAD_ADDRESS}}`: **kwalia.ai/claude-on-claude/extras**.

`extras.md` is the verbatim B2, B3, B6 and B7 extract from
`MANUSCRIPT_v4.3_2026-12-01.md` in the Founder project folder
`claude-on-claude_2026-11-27`. B2+B3 end immediately before B4, B6 before B7,
and B7 before B8. Manuscript SHA256 at extraction:
`92ce5729ca37a7b13d4454d50165bd246e230c9534bc37c5dee2cfdae6743b8d`.
Extract SHA256 (terminal blank lines trimmed):
`6f166f58db5118440c686f7185e805d411965323500b3c5aff0581daee4118c7`.
The manuscript was being edited concurrently; the four selected sections were
checked again against the current manuscript before delivery.

B1 practice files added on Founder publication order, 2 December. `practice.md`
is the verbatim B1 extract. Rebuild with the existing WeasyPrint Python:
`python scripts/build_coc_practice.py`, then `python scripts/build_coc_extras.py`.
The ZIP and individual links include all 18 named documents plus 20 letter
records. The letters contain only B1's sender/date/subject, and the tenancy
only its printed extract; no missing body text is invented. The care summary
retains its planted error. `practice-manifest.json` records source/file hashes.

Run `python3 scripts/build_coc_extras.py` to rebuild HTML and the two UTF-8 text
downloads. Requires the existing Python Markdown package. Both text downloads
keep the surrounding instructions and Check lines. All 115 fenced prompt blocks
(15 B2, 100 B3) retain their exact text, including straight quotes and indentation.
Readers can select text without JavaScript; copy buttons progressively enhance it.

To rebuild the 43-page A4 PDF using the original print design:

```bash
memcap /home/oss/.local/tools/weasyprint/venv/bin/python \
  scripts/build_coc_extras.py \
  --book-build-dir /home/oss/Exchange/FOUNDER/TO_FOUNDER/claude-on-claude_2026-11-27/interior/build
```

That directory supplies the book's `book.css` and `fonts/`; they are also in the
project's canonical Drive `interior/build/`. `extras-print.css` only adapts the
page size, supplement front matter and spacing. Fonts are embedded in the PDF.
Do not regenerate the PDF with substitute fonts. Web chrome follows the existing
site's local Instrument Serif / Plus Jakarta Sans, logo and yellow download button.

Validation: indexing regression tests, book builder regression tests, indexing
validator; verify all 115 browser code blocks against the Markdown fences, all
100 numbered B3 jobs, and extracted PDF text. Check desktop/mobile rendering,
clipboard success/denial, no-JavaScript fallback and asset downloads on Netlify's
PR preview. Manuscript reference claims are reproduced, not re-researched here.

The PDF, HTML and text files are generated; update the extract/template/styles,
then rebuild. Do not hand-edit the outputs. This task does not edit the print
manuscript or its builder; GM coordinates removal and the final book rebuild.
Undo before launch by closing the PR. After launch, revert this feature's commit
on a rollback branch through the existing PR/CI process.
