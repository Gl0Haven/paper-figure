# 画图档案：从每一张图里学

通用规范只能写到"多数好图怎么画"。具体到一位作者、一个会议、一位导师，偏好不同，也没法预先写全。
所以本技能给作者维护一份档案，画图前读取，出图后从修改和审查里学习。

档案默认在 `~/.claude/figure-profile/`（环境变量 `FIGURE_PROFILE_DIR` 可改），不在技能目录里，分享技能时不带出个人内容。
第一次用时 `python ~/.claude/skills/paper-figure/scripts/profile.py init`。

借鉴说明：观察→规则的两级晋升、按场景取用、可编辑 Markdown 存储，沿用 prose 技能的写作档案（其来源是 CIPHER 与 self-learning-skills）；
"失败观察只用于防复发、规则可降级、复发优先补自动检查"借自 patent-drafting 的受控进化机制，但去掉了它的留出集/对抗集评估，
因为画图的反馈来得快（每张图都能当场看到），不需要跨案件统计。

## 1. 画图前：读档案

```bash
python ~/.claude/skills/paper-figure/scripts/profile.py context --type method --venue acl-2col
```

输出五样东西，按顺序用：
1. 适用规则：照做。与会议硬性要求冲突时按会议。
2. 以前出过的毛病：当作出图前的自查清单，逐条确认这张图没有再犯。
3. 会议卡片：版宽、字号、字体、格式要求。
4. 参考图指纹：直接作为 `fingerprint.py compare` 的对照组，不必每次重新找参考图。
5. 作者认可过的图：风格样本。

档案为空就按 `principles.md` 的通用规范画，不要因为没有档案而停下。

## 2. 出图后：记缺陷

每轮审查（critic.md 的 A/B/C/D）发现的问题，按类别记进缺陷台账。类别用短横线英文，例如：
`text-too-small`、`too-many-words`、`wire-through-text`、`arrow-misses-border`、`near-misaligned`、`type3-font`、
`raw-identifier`（`w_pack` 原样出现）、`requirement-not-prioritized`（需求没有取舍）、`number-not-in-paper`、`emoji-glyph`、`legend-mismatch`、`ui-card-look`、`color-only-encoding`、
`example-dominates`（例子比方法更显眼）、`skeleton-clash`（骨架与最近邻工作撞车）。

```bash
python profile.py defect --cls text-too-small --desc "图内中位字号低于正文 0.45 倍" --example "overview_v2 4.5pt" --auto qa
python profile.py defect --same D1 --example "fig3 5.2pt"
```

## 3. 复发的缺陷变成自动检查

- `auto=none` 或 `auto=critic` 的类别出现第二次：判断能不能写成确定性检查。能就加到 `figkit.Figure.lint`（场景级）或
  `qa_figure.py`（成品级），然后把台账里的 auto 改掉。这比在文档里多写一条"注意"可靠得多。
- 改检查前先用历史图验证：新检查要能在出过问题的那张图上报出来，在 `examples/` 的两个示例上不误报。

## 4. 从作者的修改里学偏好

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
