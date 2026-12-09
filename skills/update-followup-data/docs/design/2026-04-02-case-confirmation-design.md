# Case Confirmation Design

## Goal

Require explicit case-confirmation on every skill invocation before workbook update work starts.

## Approved Interaction

Ask:

`这次是否提供病例材料用于综合分析？可选：提供新病例 / 沿用已有病例上下文 / 仅更新数据不分析`

## Context Priority

1. Case material in the current turn
2. User-specified local case file
3. `references/patient-context.local.md`

## Output Contract

When analysis is enabled, structure output as:

1. `事实`
2. `推断`
3. `需要警惕的风险`
4. `下次复查重点`
