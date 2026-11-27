# 质量检查规则（可复现判定依据）

写 result.json 前逐条自检，并把发现的问题写进 `checks.issues` 与 `evidence_and_boundaries`。规则给出**可复现的判定标准**，不依赖主观感觉。

## Q1 断言过宽（granularity）

判定：一条 `assertion.text` 是否包含 ≥2 个可独立验证的关系（两个谓语动词各带不同宾语，或含两个并列结论）。

- 例（过宽，需拆）：“A 升高且 B 降低” → 拆为两条。
- 例（过宽，需拆）：“X 促进 Y 的表达，从而抑制 Z” → 拆为 `X promotes expression of Y`、`Y inhibits Z`。
- 例（合格）：“在 37℃ 下，X 使 Y 的活性升高 2.3 倍” → 单一关系，保留条件与数值。
- 判定结果写 `granularity_ok`。

## Q2 证据不足 / 不对齐（evidence_aligned）

判定：`evidence.quoted_text` 是否同时满足——

1. 主体一致：引文主语 == 断言主语（不是相似实体）。
2. 方向一致：引文关系方向 == 断言 `predicate` 方向（升/降/促进/抑制不颠倒）。
3. 充分：引文单独即可支撑断言，不需要脑补。
4. 最小：去掉引文中任何一句后即不足以支撑。

- 任一不满足 → `evidence_aligned_ok=false`，`confidence.level` 降级，写清理由。
- 引文找不到 → `quoted_text=null`、`evidence_aligned_ok=false`、断言列入 `uncertain`。

## Q3 关系类型错误（predicate 方向）

判定：`predicate` 是否在 `resources/predicates.json` 中，且主动/被动方向与原文一致。

- “Y 被 X 抑制” 的主语是 Y、谓词 `is_inhibited_by` 的方向要与原文主语一致；若主语写成 X，则应用 `inhibits`。主体与方向必须同时正确，否则判为方向错误。

## Q4 主体混淆（subject_unambiguous）

判定：主语/宾语是否张冠李戴（处理组 vs 对照组、野生型 vs 突变体、疾病组 vs 健康组）。

- 例（混淆）：“对照组活性升高” 但原文是处理组 → `subject_unambiguous=false`。
- 处理组/条件信息必须写入 `conditions` 或 `subject.qualifier`，否则判为主体不明确。

## Q5 来源缺失（source_complete）

判定：`provenance.source_id` 存在且可解析到 `sources[]`；`paper_title`、`authors`、`year` 至少给出可得的字段；无法取得的字段写 `null`（不是空字符串）。

- DOI 不编造；版本不确定写 `null` 或 `published` 并说明。

## Q6 输出可解析与契约一致（读得懂）

判定：result.json 是合法 JSON；`case_id` 与输入一致；**案例原 `output_contract` 字段全部原样保留且位于约定层级**；`status` 取值在枚举内；断言数组元素符合约定结构。

- 若案例未规定结构，使用默认 schema；若已规定，不得因套用默认 schema 而改名、漏字段或额外套层。
- 用 `python /skills/weekly-skill/scripts/validate_np.py /app/output/result.json --case /input/case.json` 机械校验；0 个错误才可交付。
- 有页文本时加 `--pages /app/work/pages.jsonl`，逐字/规范化核对引文是否位于声明页；定位失败必须回原文修正。

## Q7 去重与合并（dedup & merge）

判定：断言列表里是否存在“同主体 + 同关系 + 同数值/同方向”的重复断言，或同一结论在不同段落重复出现。

- 完全重复（措辞不同但主体/关系/数值一致）→ 保留一条，其余删除，在 `changes` 记录 `merged with A00X`。
- 摘要与正文重复同一结论 → 保留正文最完整出处（页码/段落更精确），`minimality_note` 注明“摘要与 §X 重复，取正文出处”。
- 相似但数值不同（如两个实验条件不同）→ 不合并，`conditions` 区分后再保留为两条。
- 判定依据：以 `subject.name + predicate + object.name + (object.value)` 归一化后比较；方向相反（升 vs 降）不算重复。

## 判定依据记录

每个检查项把“为什么判为是/否”的一句话写进 `checks.issues` 或 `status_reason`，让他人能复现你的判定。
