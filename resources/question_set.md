# 题集（可复用任务模板）

> 说明：以下是 6 类高频科研阅读任务的输入模板，可直接复用于新论文。每类任务的共同输出契约都是 result.json（见 `schema.json`），差异只在 `result.structured_fields` 与 `result.summary`。

## T1 结论提取（断言化）

任务：阅读论文，提取关于【主题 X】的结论，拆分为原子断言并绑定证据。
附加输出：`structured_fields.topic = "X"`。

## T2 问答（回答问题并给依据）

任务：回答“【问题 Q】”，每条回答结论都要有原文证据与位置。
附加输出：`structured_fields.question = "Q"`，`result.summary` 为直接回答。

## T3 翻译（回到原文）

任务：翻译【段落/摘要】为中文，并保留原文页码/段落定位。
附加输出：`structured_fields.translation = {source_location, target_text}`。

## T4 核验（判定真伪）

任务：给定命题 P，判断原文是否支持 P；不支持则说明“未报告/无法判断/冲突”。
附加输出：`structured_fields.proposition = "P"`，`status` 反映判定结果。

## T5 知识结构化（受控字段）

任务：把论文关键结论输出为 subject-predicate-object 三元组 + 证据 + 来源。
附加输出：`structured_fields.triples` 可直接写知识图谱。

## T6 证据检索（来源回溯）

任务：对命题 P 找最小充分证据片段并给出页码/段落/图表定位。
附加输出：`structured_fields.proposition = "P"`，每条断言突出 `evidence.location`。

## 复用方法

把上述模板的“【…】”替换为具体材料/问题，配合 `/input/case.json` 与 `/input/task.md` 使用；输出仍为统一 result.json，保证下游可解析与可比较。
