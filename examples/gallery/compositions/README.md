# 组合成品：图、图注与正文引用句

这 8 张图由 `../render_compositions.py` 生成，每张都有 pdf / svg / png / pptx，用到第三方素材的另有 `.credits.md`。
组合的完整说明（单元、版式、阅读顺序、细节要求、常见错误）在 `vocabulary/compositions.json`，
用 `python scripts/vocab.py comp <id>` 查看。图注和引用句按 `references/figure-text.md` 写：
标题句给结论或机制，图注正文写读法，引用句把图号放在句首、把发现放在句末，精确数值只在正文出现一次。

所有数据都是合成的或由公式算出，图上已标 "synthetic"。用于真实论文时，数字换成实测值，
图注里的声明改成数据来源和 n。

## c01 方法总览（`method-overview-shapes`）

> **Fig. 1. A sparse expert layer replaces the encoder MLP, so each token activates two of four experts.**
> ① The image is split into 16 × 16 patches and embedded by a frozen projection (grey).
> ② Twelve pre-norm encoder blocks, read bottom-up, process N = 196 tokens of width D = 768. ③ In each block the MLP
> (outlined) is replaced by sparse experts (zoom): a router scores the four experts and sends each token to the top two;
> line width is the gate weight and dashed experts are idle. ④ A detection head predicts N × (4 + C) box and class outputs.
> Grey = frozen, blue = trained.

引用句：Step ③ of Fig. 1 is the only architectural change: the router sends each token to two of four experts, so the compute per token stays that of two MLPs however many experts are added.

分工：图给结构、形状和编号；路由公式和负载均衡损失放正文式 (2)–(3)；专家数和 top-k 的选择放实验设置。

## c02 信号链（`signal-chain`）

> **Fig. 2. Mixing with a 40 Hz local oscillator and low-pass filtering return the two-tone message to baseband.**
> Top: receive chain; the shaded columns (mixer and low-pass filter) perform the down-conversion. Bottom: the signal after each stage, on a shared time axis (0–0.5 s).
> The received signal is drawn at ×0.25 scale; the amplifier gain is 4. Blue traces still carry the 40 Hz carrier,
> orange traces are baseband. Signals are synthetic.

引用句：After the amplifier (Fig. 2, second column) the amplitude rises fourfold; the mixer output still carries an 80 Hz component (twice the carrier), which the low-pass filter removes.

分工：图给每级的波形变化；增益、截止频率和采样率放正文或表。

## c03 消融阶梯（`ablation-ladder`）

> **Fig. 3. Removing the memory module costs the most accuracy.**
> Rows 2–4 each remove one component from the full model; the last row removes all three (baseline). Removed components are dashed and crossed.
> Dots are the mean over 3 seeds and whiskers ±1 SD; the horizontal line from each dot to the dashed reference is
> the drop from the full model, also given in brackets. The axis starts at 60, so values are read from position, not length.
> Accuracy is synthetic.

引用句：Removing the memory module causes the largest drop (Fig. 3, −5.2 points), more than twice the effect of any other component.

分工：图给排序和量级；逐个种子的数值和其他指标放表。

## c04 实验流程（`experimental-setup`）

> **Fig. 4. Viability assay: the test compound reaches IC₅₀ at a lower dose than the reference.**
> ① Cells are cultured, ② dosed at eight concentrations with a multichannel pipette into ③ a 96-well plate
> (rows A–H: dose, light to dark; columns 1–3 test compound, 4–6 reference, 12 vehicle control) and ④ incubated for 48 h.
> ⑤ Viability against log dose; dashed lines mark IC₅₀. Curves are synthetic Hill curves (slope 1.2).
> Icons: Bioicons (Marcel Tisch, CC0; Servier, CC BY 3.0); see the credits file.

引用句：After 48 h of incubation (Fig. 4, step ④), the test compound halves viability at a lower dose than the reference (Fig. 4, step ⑤).

分工：图给流程顺序和器材；浓度、时长、温度放方法节；署名同时进图注或致谢。

## c05 理论与测量（`theory-vs-measurement`）

> **Fig. 5. Measured fringe spacing matches the double-slit prediction Δy = λL/d.**
> Top: setup (not to scale). Bottom: theoretical intensity (blue), single-slit envelope (grey dashed) and
> measured points (orange, synthetic) for λ = 633 nm, d = 0.25 mm, a = 0.06 mm and L = 1 m.

引用句：The measured fringe spacing agrees with the predicted 2.53 mm (Fig. 5), and the measured points stay within the noise of the synthetic data (σ = 0.03 of the peak intensity) across the central envelope.

分工：图给吻合程度和偏差位置；残差均方根和拟合参数放正文。

## c06 调度对比（`schedule-comparison`）

> **Fig. 6. Doubling the number of micro-batches from 4 to 8 shrinks the pipeline bubble from 43% to 27%.**
> Left: schedules of a four-stage pipeline on a shared time axis (rows = stages; light = forward, dark = backward,
> gaps = idle); forward and backward are assumed to take one slot each. Right: bubble fraction (S − 1)/(M + S − 1) for S = 4.

引用句：With M = 8 (Fig. 6, lower schedule) the idle fraction falls to 27%; for a fixed global batch the price is micro-batches half as large.

分工：图给对齐后的空闲长度和趋势；气泡公式在正文，前向与反向耗时不等时的修正放正文或附录。

## c07 阈值联动（`data-to-decision`）

> **Fig. 7. One threshold τ fixes the operating point in all three views.**
> (a) Score densities of negatives (grey) and positives (blue); shading above τ is the true-positive mass (blue) and the
> false-positive mass (grey). (b) ROC curve; the orange point is τ. (c) Confusion counts at τ for N = 1000 and prevalence 0.3.
> Scores are synthetic, equal-variance Gaussians with d′ = 1.5 and τ = 0.9.

引用句：Fig. 7a places τ = 0.9 just right of where the two densities cross; in Fig. 7b the same τ gives TPR 0.73 at FPR 0.18, which Fig. 7c turns into 218 true and 129 false positives.

分工：图给三视图的对应；阈值选择的依据（代价、患病率）放正文。注意引用顺序 a → b → c 与面板一致。

## c08 控制环与响应（`control-loop-response`）

> **Fig. 8. Raising the damping ratio from 0.3 to 0.7 cuts the step overshoot from 37% to 5%.**
> Top: unity-feedback loop with controller C(s) (blue) and plant P(s) (grey). Bottom: step responses of the
> second-order closed loop with ωₙ = 2π rad/s; dots mark the peaks and the dashed lines bound ±2% of the final value.

引用句：At ζ = 0.7 (Fig. 8, bottom) the response overshoots by 5% once and then settles inside the ±2% band.

分工：图给响应形状；传递函数、超调公式和调节时间放正文。
