# 设计案例：同一科学内容，本质不同的构图

这些案例演示 concept-design.md 的并行构思：对同一个方法，按惯例、对象、机制、证据四种驱动各出一个构图，
写明每个构图的主角、主空间轴、核心关系编码，以及它适合突出什么、不适合什么。
方法都是公开工作，描述按公开论文的通行理解写成，画图前要对照原文核对。`case-*.md` 是宏观构图（文字线框）；
选定的构图按 glyph 规格重建成了可编辑矢量图（`render_cases.py` → `rendered/`），数据由公式或算法计算。

- [case-lora.md](case-lora.md)：低秩适配（机器学习，模型结构）
- [case-matched-filter.md](case-matched-filter.md)：匹配滤波检测（信号处理，时序信号）
- [case-message-passing.md](case-message-passing.md)：图神经网络的消息传递（图结构数据）
- [design_records.md](design_records.md)：三个案例的 glyph 规格与设计记录（含真实的修订日志）；`render_cases.py` 把它们渲染成可编辑矢量图（`rendered/`，含 `.pptx`）
- [anti-patterns.md](anti-patterns.md)：反例与消融：过度容器化、均匀权重、过度对称、文字冗余、复杂布线
- [regression-protocol.md](regression-protocol.md)：新旧流程的对照方法

三个案例刻意选了三种不同的科学对象（权重矩阵、时间序列、图），用来检验"构图从科学对象推出来"在不同领域是否都成立。

案例之外，`examples/gallery/` 有 206 个计算单元的总览和 8 张组合成品；成品的图注与正文引用句示范在
`examples/gallery/compositions/README.md`，组合的完整说明用 `python scripts/vocab.py comp` 查看。
