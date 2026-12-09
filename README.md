# Skill Library

个人维护的 Agent Skill 库。在役 Skill 放在 `skills/`，停止维护的旧版本放在 `archive/`。

## 在役

| Skill | 用途 |
| --- | --- |
| [submit-code-workflow](skills/submit-code-workflow/SKILL.md) | 核对 Git 工作区，处理提交、推送和版本发布。 |
| [chrome-tab-group-cleanup](skills/chrome-tab-group-cleanup/SKILL.md) | 在 macOS 上盘点、导出和整理 Chrome 保存的标签页分组。 |
| [resume-design-system](skills/resume-design-system/SKILL.md) | 简历排版与多格式导出。[来源](https://github.com/0xTotoroX/resume-design-system/tree/34cb8c3d2aefd752551afd3b51be3596ad402105) |
| [update-followup-data](skills/update-followup-data/SKILL.md) | 更新随访表格。[来源](https://github.com/0xTotoroX/update-followup-data/tree/72b122114f75991ab509a6a61e8a7b97248fb6bb) |
| [typeless-dictionary-transfer](skills/typeless-dictionary-transfer/SKILL.md) | 备份和迁移 Typeless 词库，需要本机的 `typeless-dict`。[来源](https://github.com/0xTotoroX/typeless-dictionary-transfer/tree/0ddeb8efb062639eb4b12335101d7812809244c9) |
| [vps-quality-lab](skills/vps-quality-lab/SKILL.md) | 组织 VPS 交付与评测流程，运行时使用独立的 `vps-lab` CLI。[CLI 源码](https://github.com/0xTotoroX/vps-quality-lab/tree/930825be20e328869de54c89615c9595ed2599e8) |

按需安装其中一项。

```sh
npx skills add 0xTotoroX/skill-library --skill submit-code-workflow
npx skills add 0xTotoroX/skill-library --skill chrome-tab-group-cleanup
```

## 归档

归档目录保存停用版本的源码。归档条目从安装列表中排除。

| Skill | 原始版本 |
| --- | --- |
| [xhs-favorites-to-obsidian](archive/xhs-favorites-to-obsidian/SKILL.archived.md) | [3526294](https://github.com/0xTotoroX/skill-library/tree/3526294b7cd75d8197e555383f7823c8761ba034) |
| [bilibili-favorites-to-obsidian](archive/bilibili-favorites-to-obsidian/SKILL.archived.md) | [5c63166](https://github.com/0xTotoroX/skill-library/tree/5c631664b1402568dd314494cb6b5899173ff443) |
| [html-bookmarks-to-markdown](archive/html-bookmarks-to-markdown/SKILL.archived.md) | [ea1a752](https://github.com/0xTotoroX/skill-library/tree/ea1a7524cf6f1344826e367e167ff22a1645348f) |
| [x-to-obsidian](archive/x-to-obsidian/SKILL.archived.md) | [17e97d1](https://github.com/0xTotoroX/skill-library/tree/17e97d117cfafb81f00e465ca61b9d9f43ff13bc) |
| [openvault](archive/openvault/README.md) | [17a1e7c](https://github.com/0xTotoroX/openvault/tree/17a1e7c23abafb4f310b898565799677f1be36de) |
