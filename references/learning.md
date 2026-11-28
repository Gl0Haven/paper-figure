# 画图档案：从每一张图里学

通用规范只能写到"多数好图怎么画"。具体到一位作者、一个会议、一位导师，偏好不同，也没法预先写全。
所以本技能给作者维护一份档案，画图前读取，出图后从修改和审查里学习。

档案默认在 `~/.claude/figure-profile/`（环境变量 `FIGURE_PROFILE_DIR` 可改），不在技能目录里，分享技能时不带出个人内容。
第一次用时 `python ~/.claude/skills/paper-figure/scripts/profile.py init`。

借鉴说明：观察→规则的两级晋升、按场景取用、可编辑 Markdown 存储，沿用 prose 技能的写作档案（其来源是 CIPHER 与 self-learning-skills）；
"失败观察只用于防复发、规则可降级、复发优先补自动检查"借自 patent-drafting 的受控进化机制，但去掉了它的留出集/对抗集评估，
因为画图的反馈来得快（每张图都能当场看到），不需要跨案件统计。

## 0. 先分清学到的是哪一种东西（2026-11-28 重构）

| 类别 | 例 | 记到哪里 | 能不能推广 |
|---|---|---|---|
| 客观缺陷 | 字号低于下限、线穿字、Type 3、图里有正文没有的数字 | `defect` | 能，复发就补自动检查 |
| 作者偏好 | "全文统一 Times""配色我来定" | `observe --src explicit`，作者同意后 `promote` | 在作者说的范围内 |
| 领域惯例 | 模型编辑方向的方法图常用冻结主干加放大层 | 参考图卡片（reference-study.md），必要时 `observe --src exemplar`，范围带领域 | 只在这个领域、这种图的角色 |
| 条件化设计经验 | "分组靠对齐已经够时，去掉外框更清楚" | Design Spec 的违背记录；多次任务都成立再 `observe` | 写明条件后可以 |
| 单次任务决定 | 这张 Figure 1 选了机制驱动构图、否了以输入序列为主角的构图 | `composition`（构图决定） | 不能，只作为以后的参考理由 |

试用中最大的错误是把单次任务的拒绝推广成了全局规则（"首轮概念被否" → "主图默认沿用近邻骨架"）。记录时先问：这是哪一类？

**范围。** scope 写成 `图的角色/会议/元素/领域`，例如 `method/acl/composition/model-editing`。领域可以是研究方向，也可以是科学对象
（`signal-processing`、`graph`、`sequence`）。范围取窄：只在一次模型编辑方法图里观察到的，不要记成 `*/*/*`。

## 1. 画图前：读档案

```bash
python ~/.claude/skills/paper-figure/scripts/profile.py context --type method --venue acl-2col --domain model-editing
```

输出六样东西，按顺序用（第六样是以前的构图决定，只当参考理由）：
1. 适用规则：照做。与会议硬性要求冲突时按会议。
2. 以前出过的毛病：当作出图前的自查清单，逐条确认这张图没有再犯。
3. 会议卡片：版宽、字号、字体、格式要求。
4. 参考图指纹：直接作为 `fingerprint.py compare` 的对照组，不必每次重新找参考图。
5. 作者认可过的图：风格样本。

档案为空就按 `principles.md` 的通用规范画，不要因为没有档案而停下。

## 2. 出图后：记缺陷（只记客观缺陷）

每轮审查（critic.md 的 A/B/C/D）发现的问题，按类别记进缺陷台账。类别用短横线英文，例如：
`text-too-small`、`too-many-words`、`wire-through-text`、`arrow-misses-border`、`near-misaligned`、`type3-font`、
`raw-identifier`（`w_key` 原样出现）、`requirement-not-prioritized`（需求没有取舍）、`number-not-in-paper`、`emoji-glyph`、`legend-mismatch`、`ui-card-look`、`color-only-encoding`、
`example-dominates`（例子比方法更显眼）。
`ui-card-look`、`example-dominates`、`requirement-not-prioritized` 这类偏设计判断的类别可以记，但不补成自动检查，它们是否成立取决于构图（critic.md C 节）。

```bash
python profile.py defect --cls text-too-small --desc "图内中位字号低于正文 0.45 倍" --example "overview_v2 4.5pt" --auto qa
python profile.py defect --same D1 --example "fig3 5.2pt"
```

## 3. 复发的缺陷变成自动检查

- `auto=none` 或 `auto=critic` 的类别出现第二次：判断能不能写成确定性检查。能就加到 `figkit.Figure.lint`（场景级）或
  `qa_figure.py`（成品级），然后把台账里的 auto 改掉。这比在文档里多写一条"注意"可靠得多。
- 改检查前先用历史图验证：新检查要能在出过问题的那张图上报出来，在 `examples/` 的两个示例上不误报。

## 4. 从作者的修改和选择里学偏好

作者接受或否掉一个构图时，记构图决定，理由比结果重要：

```bash
python profile.py composition --fig "Fig.1 构图 A" --drive object --status rejected   --reason "输入序列做主角看不出新增模块装在哪一层" --scope method/acl/composition/model-editing
```


信号按可靠程度：
- explicit：作者说"以后都这样""不要再用 X"。可以直接升规则。
- user-edit：作者手改了图（在 PowerPoint/Inkscape 里改了颜色、删了框、改了措辞）。拿到改后的版本，对比前后差异。
- advisor / reviewer：导师批注、审稿意见里关于图的部分。
- exemplar：作者指定的参考图里三张以上共有的做法。
- critic：独立审查反复指出、作者也同意的做法。

记录前先查同范围有没有意思相同的观察，有就 `--same`：

```bash
python profile.py observe --scope method/acl/color --src user-edit \
  --pref "冻结模块只用灰色，不加雪花图标" --example "删除了全部雪花"
```

范围取窄：只在 ACL 方法图里观察到的，记成 `method/acl/color`，不要记成 `*/*/*`。

## 5. 升级、降级

- 同一观察出现两次，或来源是 explicit：交付时用一句话问作者"要不要记为规则"。同意才 `promote`；作者改了措辞，用 `--pref`。
- 规则用了之后作者又改回去，或导致新的缺陷：`retire R编号 --reason "…"`，并在交付说明里告诉作者。降级不需要等更多样本。
- 升级和停用都告诉作者，不悄悄改。

## 6. 参考图与样本

- 参考图：`fingerprint.py measure` 后 `profile.py exemplar <名字> --json ... --venue ... --type ...` 登记，附一句结构说明。
- 作者认可的成图放进 `samples/`。它们的指纹是"作者自己的风格"，与参考图冲突时以作者为准（但字号下限、会议要求除外）。

## 7. 边界

- 只学作者本人的偏好。帮别人画的图、审别人稿件时看到的图，不写进档案。
- 档案只存结论、指纹和短说明，不存别人论文的图片全文或大段文字。
- 规则不能覆盖：图与论文内容一致、会议硬性要求、字号下限。
- 不确定一处修改是不是偏好时，宁可不记。
