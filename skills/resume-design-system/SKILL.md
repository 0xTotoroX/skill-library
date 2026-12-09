---
name: resume-design-system
description: Apply a reusable Chinese resume design system with four precise themes to user-provided resume content. Use when the user asks to design, redesign, package, preview, export, or make editable versions of a resume/简历 with 主题1/主题2/主题3/主题4, HTML/PDF/PNG deliverables, native editable Word/DOCX output, or an AI-generated background resume edition.
---

# Resume Design System

Turn user-provided resume content into a polished resume using one of four built-in themes. This skill preserves design language, layout rules, export workflow, editable Word rules, and quality checks only. It must not assume the user's profession, section structure, certificates, or achievements.

## Core Rule

The user provides the resume content first. Treat their content as the source of truth.

- Do not reuse bundled example content from prior work.
- Do not force any industry-specific structure unless the user provides that structure or asks for advice.
- If the user gives unstructured notes, organize them into a resume shape that fits their target role.
- If essential facts are missing, ask short follow-up questions instead of inventing.

## Source And Artifact Contract

- Content source: use the user's current Markdown, HTML, pasted notes, or original document as explicitly stated. Do not silently switch sources.
- HTML is the source for visual layout. PDF and PNG are rendered artifacts from the verified HTML.
- DOCX is not a rendered artifact. When the user asks for editable Word, build a native Word document with tables, paragraphs, styles, links, and images. Do not rely on PDF-to-Word as the final deliverable.
- If a visual theme uses complex background art, simplify the DOCX version when needed so the Word file remains readable and editable.
- When the user asks to evolve HTML while keeping Markdown synchronized, update both. For layout-only changes, Markdown does not need to change unless the user asks.

## Workflow

1. Intake content.
   - Use `references/intake-schema.md` only as a flexible checklist.
   - Confirm desired output folder, selected theme, and export formats.
2. Choose the theme.
   - `主题1`: minimalist general edition. White page, single-column, line-led, highly readable and broadly compatible.
   - `主题2`: narrative background poster edition. Visual/storytelling background for HTML/PDF/PNG; DOCX should keep editability first.
   - `主题3`: structured black-label archive edition. Strong black title bars, table-like rows, formal and compact.
   - `主题4`: refined black-and-white dossier edition. Premium archive feeling, balanced panels, two-column rhythm where useful.
3. Build the resume.
   - Create or adapt HTML/CSS from the theme rules in `references/design-system.md` and `references/schemes.md`.
   - Fit the user's actual content; add, remove, merge, or reorder sections according to the resume's purpose.
   - Name files `{姓名}_简历.html`, `{姓名}_简历.pdf`, `{姓名}_简历.png` unless the user asks otherwise.
4. Render and verify.
   - Open the HTML in a browser.
   - Export PNG/PDF from the verified HTML.
   - Check image rendering, page balance, margins, line wrapping, and overflow.
5. Create editable Word only when requested.
   - Use native DOCX construction, not PDF conversion, for the final editable file.
   - Use Word tables and paragraph styles for layout; avoid absolute text boxes except for truly decorative elements.
   - Verify the DOCX by opening or converting it to PDF and checking page count, text clipping, image rendering, and links.
6. Clean temporary files.
   - Keep only requested deliverables and intentional source assets.
   - Delete failed renders and scratch files.

## Reference Loading

- For input requirements, read `references/intake-schema.md`.
- For visual rules and CSS direction, read `references/design-system.md`.
- For choosing among the four themes, read `references/schemes.md`.
- For `主题2` background generation, read `references/background-prompt.md`.

## Output Defaults

Default package:

- HTML
- PDF
- PNG product preview

Create `.docx` only when the user explicitly asks for editable Word output. Prefer native Word generation; use PDF-to-Word only as a quick diagnostic or rough draft and label it as such.

## Quality Bar

- The design must serve the content, not trap the user in a fixed industry template.
- One-page output is preferred when feasible; readability is more important than decoration.
- Keep section spacing consistent, header height balanced, and top/bottom page margins visually even.
- Avoid hidden overflow in PDF export. The PDF is the final truth, not just the browser preview.
- For DOCX, editability is the final truth: text should be normal paragraphs/list items, layout should be tables/styles, images should be replaceable, and links should remain clickable.
