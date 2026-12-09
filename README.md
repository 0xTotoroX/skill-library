# Skill Library

个人维护的 Agent Skill 库。在役 Skill 放在 `skills/`，停止维护的旧版本放在 `archive/`。

## 在役

| Skill | 用途 |
| --- | --- |
| [submit-code-workflow](skills/submit-code-workflow/SKILL.md) | 核对 Git 工作区，处理提交、推送和版本发布。 |
| [chrome-tab-group-cleanup](skills/chrome-tab-group-cleanup/SKILL.md) | 在 macOS 上盘点、导出和整理 Chrome 保存的标签页分组。 |
| [resume-design-system](skills/resume-design-system/SKILL.md) | 简历排版与多格式导出。[来源](https://github.com/0xTotoroX/resume-design-system/tree/8e4007a7b6bf2899810e458f47c58e97ca347ccb) |
| [update-followup-data](skills/update-followup-data/SKILL.md) | 更新随访表格。[来源](https://github.com/0xTotoroX/update-followup-data/tree/2ef254d901c77c82c786c621b3cccc243e59482b) |
| [typeless-dictionary-transfer](skills/typeless-dictionary-transfer/SKILL.md) | 备份和迁移 Typeless 词库，需要本机的 `typeless-dict`。[来源](https://github.com/0xTotoroX/typeless-dictionary-transfer/tree/745e5948a45cd206d0b13e081d76f94456e8e74d) |
| [vps-quality-lab](skills/vps-quality-lab/SKILL.md) | 组织 VPS 交付与评测流程，运行时使用独立的 `vps-lab` CLI。[CLI 源码](https://github.com/0xTotoroX/vps-quality-lab/tree/6419f63b460c24d44b13d152517b2e2d82d2071a) |

按需安装其中一项。

```sh
npx skills add 0xTotoroX/skill-library --skill submit-code-workflow
npx skills add 0xTotoroX/skill-library --skill chrome-tab-group-cleanup
```

## 归档

归档目录保存停用版本的源码。归档条目从安装列表中排除。

| Skill | 原始版本 |
| --- | --- |
| [xhs-favorites-to-obsidian](archive/xhs-favorites-to-obsidian/SKILL.archived.md) | [a6ac186](https://github.com/0xTotoroX/skill-library/tree/a6ac186a81d1c23238fed5aa5c1369181c817ca0) |
| [bilibili-favorites-to-obsidian](archive/bilibili-favorites-to-obsidian/SKILL.archived.md) | [7553da6](https://github.com/0xTotoroX/skill-library/tree/7553da6252c84bb938bad86fc69193a7b8b16004) |
| [html-bookmarks-to-markdown](archive/html-bookmarks-to-markdown/SKILL.archived.md) | [0157e7f](https://github.com/0xTotoroX/skill-library/tree/0157e7ffd29d44594ec1ebd746327c28ff4825f0) |
| [x-to-obsidian](archive/x-to-obsidian/SKILL.archived.md) | [23bbd00](https://github.com/0xTotoroX/skill-library/tree/23bbd00f16b7374b1af58ef701d2319a68f1bfdc) |
| [openvault](archive/openvault/README.md) | [2f523a2](https://github.com/0xTotoroX/openvault/tree/2f523a27abc2e556a399a2c5afa5bbbee9d3258e) |
