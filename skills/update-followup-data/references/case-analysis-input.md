# Case Analysis Input

Use this reference when the user enables case-aware analysis.

## Required First Question

Ask exactly one mode-confirmation question before any workbook update work starts:

`这次是否提供病例材料用于综合分析？可选：提供新病例 / 沿用已有病例上下文 / 仅更新数据不分析`

If the current turn already contains a case file path or case narrative, still ask the same question and acknowledge the detected material.

## Accepted Case Sources

- Case narrative pasted directly in the conversation
- Local file path explicitly provided by the user
- Images, PDFs, or report screenshots attached in the current turn
- Local private baseline context in `patient-context.local.md`

## Context Priority

Use case context in this order:

1. Materials provided in the current turn
2. User-specified local case file
3. `patient-context.local.md`

## Output Structure

When analysis is enabled, structure the medical synthesis as:

- `事实`
- `推断`
- `需要警惕的风险`
- `下次复查重点`

Keep facts and inferences separate. If the user asks for the latest research or guidelines, verify against current primary sources before answering.
